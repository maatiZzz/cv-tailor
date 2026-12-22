"""Offer normalization helpers: canonical URL, stable ID, HTML cleanup, workplace mode."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup

TRACKING_PARAMS_EXACT = {"gclid", "fbclid", "ref", "source"}


def canonical_url(url: str) -> str:
    """Normalize a URL for deduplication and stable ID generation."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or ""
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    elif path == "/":
        path = ""

    kept_params = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        key_low = key.lower()
        if key_low.startswith("utm_") or key_low in TRACKING_PARAMS_EXACT:
            continue
        kept_params.append((key, value))
    query = urlencode(kept_params, doseq=True)
    return urlunparse((scheme, netloc, path, "", query, ""))


def make_offer_id(url: str) -> str:
    """Derive a stable 12-character SHA-1 identifier from a canonical URL."""
    canon = canonical_url(url)
    return hashlib.sha1(canon.encode("utf-8")).hexdigest()[:12]


def html_to_text(raw_html: str) -> str:
    """Strip HTML tags and collapse whitespace into clean plain text."""
    if not raw_html:
        return ""
    soup = BeautifulSoup(raw_html, "html.parser")
    text = soup.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def detect_workplace_mode(text: str) -> str:
    """Infer workplace mode (hybrid, remote, onsite, or unknown) from text."""
    low = (text or "").lower()
    has_hybrid = any(tok in low for tok in ("hybryd", "hybrid"))
    has_remote = any(tok in low for tok in ("zdaln", "remote", "telecommute", "work from home"))
    has_onsite = any(
        tok in low
        for tok in ("stacjonar", "on-site", "onsite", "on site", "z biura", "office-based")
    )

    if has_hybrid or (has_remote and has_onsite):
        return "hybrid"
    if has_remote:
        return "remote"
    if has_onsite:
        return "onsite"
    return "unknown"
