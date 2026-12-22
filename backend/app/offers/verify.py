"""Deterministic freshness verification for fetched job offer pages."""

from __future__ import annotations

import dataclasses
import datetime
import re
from typing import Any, Literal
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from app.offers.jsonld import extract_jsonld_job_postings
from app.offers.normalize import canonical_url, html_to_text

WARSAW_TZ = ZoneInfo("Europe/Warsaw")

FreshnessStatus = Literal["ACTIVE", "EXPIRED", "UNVERIFIED"]

EXPIRY_MARKERS = (
    "oferta wygasła",
    "oferta wygasla",
    "ogłoszenie wygasło",
    "ogloszenie wygaslo",
    "ogłoszenie archiwalne",
    "ogloszenie archiwalne",
    "rekrutacja zakończona",
    "rekrutacja zakonczona",
    "oferta nieaktualna",
    "ogłoszenie nieaktualne",
    "no longer available",
    "position has been filled",
    "job is closed",
    "this job has expired",
    "offer expired",
    "offer has expired",
)

LISTING_ROOT_SUFFIXES = (
    "/jobs",
    "/careers",
    "/kariera",
    "/oferty-pracy",
    "/praca",
    "/job-offers",
    "/oferty",
)


@dataclasses.dataclass(frozen=True)
class FetchedPage:
    """Minimal representation of a fetched offer page for pure freshness checks."""

    requested_url: str
    final_url: str
    status_code: int
    html: str = ""
    error: str | None = None
    robots_disallowed: bool = False


@dataclasses.dataclass(frozen=True)
class FreshnessResult:
    """Outcome of deterministic offer freshness evaluation."""

    status: FreshnessStatus
    reason: str
    checked_at: str
    stale: bool = False
    posting: dict[str, Any] | None = None


def _parse_iso_datetime(
    raw: str | None, *, end_of_day_if_date_only: bool = False
) -> datetime.datetime | None:
    s = (raw or "").strip()
    if not s:
        return None
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        parsed_date = datetime.date.fromisoformat(s)
        parsed_time = (
            datetime.time(23, 59, 59) if end_of_day_if_date_only else datetime.time(0, 0, 0)
        )
        return datetime.datetime.combine(parsed_date, parsed_time, tzinfo=WARSAW_TZ)
    try:
        normalized = s.replace("Z", "+00:00")
        dt = datetime.datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=WARSAW_TZ)
        return dt.astimezone(WARSAW_TZ)
    except ValueError:
        match = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
        if match:
            parsed_date = datetime.date.fromisoformat(match.group(1))
            parsed_time = (
                datetime.time(23, 59, 59) if end_of_day_if_date_only else datetime.time(0, 0, 0)
            )
            return datetime.datetime.combine(parsed_date, parsed_time, tzinfo=WARSAW_TZ)
        return None


def is_redirect_to_listing(orig_url: str, final_url: str) -> bool:
    """Return True if the final URL redirected to a site root, listing page, or parent path."""
    orig_c = canonical_url(orig_url)
    fin_c = canonical_url(final_url)
    if not orig_c or not fin_c or orig_c == fin_c:
        return False

    orig_path = urlparse(orig_c).path.rstrip("/")
    fin_path = urlparse(fin_c).path.rstrip("/")

    if not orig_path:
        return False
    if not fin_path:
        return True

    fin_low = fin_path.lower()
    orig_low = orig_path.lower()
    if any(fin_low == s or fin_low.endswith(s) for s in LISTING_ROOT_SUFFIXES):
        if not any(orig_low == s or orig_low.endswith(s) for s in LISTING_ROOT_SUFFIXES):
            return True

    return len(fin_path) < len(orig_path) and orig_low.startswith(fin_low + "/")


def _compute_stale(posted_at: str | None, now_warsaw: datetime.datetime, max_age_days: int) -> bool:
    dt = _parse_iso_datetime(posted_at, end_of_day_if_date_only=False)
    if dt is None:
        return False
    age_days = (now_warsaw - dt).total_seconds() / 86400.0
    return age_days > max_age_days


def _normalize_now(now: datetime.datetime | None) -> datetime.datetime:
    if now is None:
        return datetime.datetime.now(WARSAW_TZ)
    if now.tzinfo is None:
        return now.replace(tzinfo=WARSAW_TZ)
    return now.astimezone(WARSAW_TZ)


def verify_offer_html(
    page: FetchedPage,
    *,
    now: datetime.datetime | None = None,
    max_age_days: int = 30,
) -> FreshnessResult:
    """Classify offer freshness deterministically from a fetched HTTP response."""
    now_warsaw = _normalize_now(now)
    checked_at = now_warsaw.isoformat(timespec="seconds")

    if page.robots_disallowed:
        return FreshnessResult(
            status="UNVERIFIED",
            reason="robots.txt disallows access",
            checked_at=checked_at,
        )

    if page.error or page.status_code == 0:
        return FreshnessResult(
            status="UNVERIFIED",
            reason=f"connection error: {page.error or 'timeout'}",
            checked_at=checked_at,
        )
    if page.status_code in (404, 410):
        return FreshnessResult(
            status="EXPIRED",
            reason=f"HTTP {page.status_code}",
            checked_at=checked_at,
        )
    if page.status_code >= 400:
        return FreshnessResult(
            status="UNVERIFIED",
            reason=f"HTTP {page.status_code}",
            checked_at=checked_at,
        )

    if is_redirect_to_listing(page.requested_url, page.final_url):
        return FreshnessResult(
            status="EXPIRED",
            reason="redirect to listing page",
            checked_at=checked_at,
        )

    postings = extract_jsonld_job_postings(page.html, base_url=page.final_url)
    first_posting = postings[0] if postings else None
    posted_at = first_posting.get("posted_at") if first_posting else None
    valid_through = first_posting.get("valid_through") if first_posting else None
    stale = _compute_stale(posted_at, now_warsaw, max_age_days)

    if valid_through:
        vt_dt = _parse_iso_datetime(valid_through, end_of_day_if_date_only=True)
        if vt_dt is not None and vt_dt < now_warsaw:
            short_date = vt_dt.strftime("%Y-%m-%d")
            return FreshnessResult(
                status="EXPIRED",
                reason=f"validThrough {short_date}",
                checked_at=checked_at,
                stale=stale,
                posting=first_posting,
            )

    visible_low = html_to_text(page.html).lower()
    for marker in EXPIRY_MARKERS:
        if marker in visible_low:
            return FreshnessResult(
                status="EXPIRED",
                reason=f"expiry marker: {marker}",
                checked_at=checked_at,
                stale=stale,
                posting=first_posting,
            )

    if stale:
        return FreshnessResult(
            status="UNVERIFIED",
            reason=f"stale: older than {max_age_days} days",
            checked_at=checked_at,
            stale=True,
            posting=first_posting,
        )

    if first_posting is not None:
        return FreshnessResult(
            status="ACTIVE",
            reason="JSON-LD JobPosting active",
            checked_at=checked_at,
            stale=False,
            posting=first_posting,
        )

    return FreshnessResult(
        status="UNVERIFIED",
        reason="no clear freshness signal",
        checked_at=checked_at,
    )
