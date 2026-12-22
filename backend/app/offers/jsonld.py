"""Extract schema.org JobPosting entries from HTML JSON-LD blocks."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.offers.normalize import detect_workplace_mode, html_to_text


def _iter_job_posting_nodes(node: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, list):
        for item in node:
            found.extend(_iter_job_posting_nodes(item))
    elif isinstance(node, dict):
        node_type = node.get("@type")
        is_jp = False
        if isinstance(node_type, str):
            is_jp = node_type.strip().lower() == "jobposting"
        elif isinstance(node_type, list):
            is_jp = any(str(t).strip().lower() == "jobposting" for t in node_type)
        if is_jp:
            found.append(node)
        if "@graph" in node:
            found.extend(_iter_job_posting_nodes(node["@graph"]))
    return found


def _extract_location(job_loc: Any, job_loc_type: Any = None) -> str:
    parts: list[str] = []
    locs = job_loc if isinstance(job_loc, list) else ([job_loc] if job_loc else [])
    for loc in locs:
        if isinstance(loc, str):
            parts.append(loc)
        elif isinstance(loc, dict):
            addr = loc.get("address")
            if isinstance(addr, str):
                parts.append(addr)
            elif isinstance(addr, dict):
                for key in ("addressLocality", "addressRegion", "addressCountry"):
                    val = addr.get(key)
                    if isinstance(val, str) and val.strip():
                        parts.append(val.strip())
                    elif isinstance(val, dict) and val.get("name"):
                        parts.append(str(val["name"]).strip())
            elif loc.get("name"):
                parts.append(str(loc["name"]).strip())
    if str(job_loc_type or "").upper() == "TELECOMMUTE" and "remote" not in " ".join(parts).lower():
        parts.append("Remote")
    unique = list(dict.fromkeys(p for p in parts if p))
    return ", ".join(unique)


def extract_jsonld_job_postings(html: str, base_url: str = "") -> list[dict[str, Any]]:
    """Extract normalized JobPosting dicts from application/ld+json script tags."""
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    scripts = soup.find_all("script", attrs={"type": re.compile(r"application/ld\+json", re.I)})
    postings: list[dict[str, Any]] = []
    for script in scripts:
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            continue
        for jp in _iter_job_posting_nodes(payload):
            org = jp.get("hiringOrganization")
            company = ""
            if isinstance(org, dict):
                company = str(org.get("name") or "").strip()
            elif isinstance(org, str):
                company = org.strip()

            raw_url = str(jp.get("url") or "").strip()
            if raw_url and base_url:
                resolved_url = urljoin(base_url, raw_url)
            else:
                resolved_url = raw_url or base_url

            loc = _extract_location(jp.get("jobLocation"), jp.get("jobLocationType"))
            desc = html_to_text(str(jp.get("description") or ""))
            if str(jp.get("jobLocationType") or "").upper() == "TELECOMMUTE":
                workplace = "remote"
            else:
                workplace = detect_workplace_mode(f"{loc} {desc[:500]}")

            postings.append(
                {
                    "title": str(jp.get("title") or jp.get("name") or "").strip(),
                    "company": company,
                    "location": loc,
                    "workplace_mode": workplace,
                    "url": resolved_url,
                    "posted_at": str(jp.get("datePosted") or "").strip() or None,
                    "valid_through": str(jp.get("validThrough") or "").strip() or None,
                    "description_text": desc,
                }
            )
    return postings
