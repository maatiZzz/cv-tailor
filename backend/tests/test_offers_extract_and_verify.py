"""Offline tests for URL normalization, JSON-LD extraction, and freshness verification."""

from __future__ import annotations

import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.offers.jsonld import extract_jsonld_job_postings
from app.offers.normalize import canonical_url, detect_workplace_mode, html_to_text, make_offer_id
from app.offers.verify import FetchedPage, is_redirect_to_listing, verify_offer_html

WARSAW_TZ = ZoneInfo("Europe/Warsaw")
FIXED_NOW = datetime.datetime(2026, 11, 20, 12, 0, 0, tzinfo=WARSAW_TZ)


def test_canonical_url_strips_tracking_and_trailing_slash() -> None:
    raw = "HTTPS://Example.ORG/jobs/123/?utm_source=x&gclid=abc&keep=1#frag"
    assert canonical_url(raw) == "https://example.org/jobs/123?keep=1"
    assert make_offer_id(raw) == make_offer_id("https://example.org/jobs/123?keep=1")


def test_html_to_text_and_workplace_detection() -> None:
    assert html_to_text("<p>Hello   <b>world</b></p>") == "Hello world"
    assert detect_workplace_mode("Praca hybrydowa w Gdańsku") == "hybrid"
    assert detect_workplace_mode("100% remote role") == "remote"
    assert detect_workplace_mode("On-site in Warsaw") == "onsite"
    assert detect_workplace_mode("Python developer") == "unknown"


def test_extract_jsonld_job_posting_fixture(fixtures_dir: Path) -> None:
    html = (fixtures_dir / "jsonld_job.html").read_text(encoding="utf-8")
    postings = extract_jsonld_job_postings(html, base_url="https://example.org/jobs/1")

    assert len(postings) == 1
    first = postings[0]
    assert first["title"]
    assert first["company"]
    assert first["posted_at"] == "2026-11-18"
    assert first["valid_through"] == "2026-12-20"


def test_verify_http_status_and_errors() -> None:
    assert (
        verify_offer_html(
            FetchedPage("https://example.org/jobs/1", "https://example.org/jobs/1", 404),
            now=FIXED_NOW,
        ).status
        == "EXPIRED"
    )
    assert (
        verify_offer_html(
            FetchedPage("https://example.org/jobs/1", "https://example.org/jobs/1", 410),
            now=FIXED_NOW,
        ).status
        == "EXPIRED"
    )
    assert (
        verify_offer_html(
            FetchedPage("https://example.org/jobs/1", "https://example.org/jobs/1", 403),
            now=FIXED_NOW,
        ).status
        == "UNVERIFIED"
    )
    assert (
        verify_offer_html(
            FetchedPage("https://example.org/jobs/1", "https://example.org/jobs/1", 500),
            now=FIXED_NOW,
        ).status
        == "UNVERIFIED"
    )
    assert (
        verify_offer_html(
            FetchedPage(
                "https://example.org/jobs/1",
                "https://example.org/jobs/1",
                0,
                error="timeout",
            ),
            now=FIXED_NOW,
        ).status
        == "UNVERIFIED"
    )
    assert (
        verify_offer_html(
            FetchedPage(
                "https://example.org/jobs/1",
                "https://example.org/jobs/1",
                0,
                robots_disallowed=True,
            ),
            now=FIXED_NOW,
        ).status
        == "UNVERIFIED"
    )


def test_verify_redirect_to_listing() -> None:
    assert is_redirect_to_listing(
        "https://example.org/careers/junior-dev-999",
        "https://example.org/careers",
    )
    res = verify_offer_html(
        FetchedPage(
            "https://example.org/careers/junior-dev-999",
            "https://example.org/careers",
            200,
            html="<html><body>All openings</body></html>",
        ),
        now=FIXED_NOW,
    )
    assert res.status == "EXPIRED"
    assert "redirect" in res.reason


def test_verify_validthrough_past_and_active_with_injected_clock(fixtures_dir: Path) -> None:
    past_html = (fixtures_dir / "verify_expired_validthrough.html").read_text(encoding="utf-8")
    active_html = (fixtures_dir / "jsonld_job.html").read_text(encoding="utf-8")

    past_res = verify_offer_html(
        FetchedPage("https://example.org/past", "https://example.org/past", 200, html=past_html),
        now=FIXED_NOW,
    )
    active_res = verify_offer_html(
        FetchedPage(
            "https://example.org/active", "https://example.org/active", 200, html=active_html
        ),
        now=FIXED_NOW,
    )

    assert past_res.status == "EXPIRED"
    assert "validThrough 2026-11-01" in past_res.reason
    assert active_res.status == "ACTIVE"
    assert active_res.posting is not None


def test_verify_expiry_marker_csr_and_stale(fixtures_dir: Path) -> None:
    marker_html = (fixtures_dir / "verify_expired_marker.html").read_text(encoding="utf-8")
    csr_html = (fixtures_dir / "verify_csr_no_jsonld.html").read_text(encoding="utf-8")
    stale_html = (
        (fixtures_dir / "jsonld_job.html")
        .read_text(encoding="utf-8")
        .replace("2026-11-18", "2026-09-01")
    )

    marker_res = verify_offer_html(
        FetchedPage(
            "https://example.org/marker", "https://example.org/marker", 200, html=marker_html
        ),
        now=FIXED_NOW,
    )
    csr_res = verify_offer_html(
        FetchedPage("https://example.org/csr", "https://example.org/csr", 200, html=csr_html),
        now=FIXED_NOW,
    )
    stale_res = verify_offer_html(
        FetchedPage("https://example.org/stale", "https://example.org/stale", 200, html=stale_html),
        now=FIXED_NOW,
    )

    assert marker_res.status == "EXPIRED"
    assert "offer expired" in marker_res.reason
    assert csr_res.status == "UNVERIFIED"
    assert stale_res.status == "UNVERIFIED"
    assert stale_res.stale is True
