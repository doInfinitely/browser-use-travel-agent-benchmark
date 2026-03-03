#!/usr/bin/env python3
"""Script 1: Discover travel sites via seed list + DuckDuckGo search, verify with OpenAI."""

import argparse
import json
import re
import time
from datetime import datetime
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS

from models import DiscoveredSite, DiscoverySummary
from shared import (
    DISCOVERED_SITES_PATH,
    ensure_output_dir,
    fetch_with_captcha_prompt,
    get_captcha_queue,
    get_openai_client,
    prompt_for_captchas,
    retry_after_captcha,
    setup_logging,
)

# ── Constants ────────────────────────────────────────────────────────────────

SEED_SITES: list[dict[str, str]] = [
    {"url": "https://www.kayak.com", "name": "Kayak"},
    {"url": "https://www.skyscanner.com", "name": "Skyscanner"},
    {"url": "https://www.booking.com", "name": "Booking.com"},
    {"url": "https://www.expedia.com", "name": "Expedia"},
    {"url": "https://www.hotels.com", "name": "Hotels.com"},
    {"url": "https://www.priceline.com", "name": "Priceline"},
    {"url": "https://www.tripadvisor.com", "name": "TripAdvisor"},
    {"url": "https://www.rome2rio.com", "name": "Rome2Rio"},
    {"url": "https://www.rentalcars.com", "name": "Rentalcars.com"},
    {"url": "https://www.momondo.com", "name": "Momondo"},
    {"url": "https://www.airbnb.com", "name": "Airbnb"},
    {"url": "https://www.vrbo.com", "name": "VRBO"},
    {"url": "https://www.hopper.com", "name": "Hopper"},
    {"url": "https://www.google.com/travel/flights", "name": "Google Flights"},
    {"url": "https://www.google.com/travel/hotels", "name": "Google Hotels"},
]

SEARCH_QUERIES = [
    # Core booking
    "flight booking websites",
    "hotel booking sites",
    "car rental websites",
    "vacation rental booking",
    "train ticket booking",
    "cruise booking sites",
    "bus ticket booking online",
    "ferry booking websites",
    # Comparison & deals
    "compare flight prices",
    "compare hotel prices online",
    "cheapest car rental comparison",
    "budget travel sites",
    "travel package deals",
    "last minute travel deals",
    "cheap airline tickets websites",
    # Planning & itinerary
    "travel itinerary tools",
    "trip planning websites",
    "travel route planner",
    "road trip planning tools",
    # Niche travel
    "luxury travel booking",
    "business travel booking platform",
    "hostel booking websites",
    "airport transfer booking",
    "travel insurance comparison",
    "adventure travel booking",
    "group travel booking sites",
    "pet friendly hotel booking",
    "all inclusive resort booking",
    "ski resort booking websites",
]

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


# ── Helpers ──────────────────────────────────────────────────────────────────


def normalize_url(url: str) -> str:
    """Strip path/query, ensure https, return canonical base URL."""
    parsed = urlparse(url)
    scheme = "https"
    netloc = parsed.netloc or parsed.path.split("/")[0]
    netloc = netloc.lower().rstrip("/")
    if netloc.startswith("www."):
        pass  # keep www for consistency
    return f"{scheme}://{netloc}"


def domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    netloc = parsed.netloc or parsed.path.split("/")[0]
    return netloc.lower()


def fetch_page_snippet(url: str) -> dict | None:
    """Fetch a page and return title + meta description + body snippet.

    Uses shared CAPTCHA detection — prompts user to solve in browser if needed.
    """
    resp = fetch_with_captcha_prompt(url)
    if resp is None:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""

    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"})
    if meta_tag and meta_tag.get("content"):
        meta_desc = meta_tag["content"].strip()

    body_text = ""
    if soup.body:
        body_text = soup.body.get_text(separator=" ", strip=True)[:500]

    return {"title": title, "meta_description": meta_desc, "body_snippet": body_text}


def verify_site_with_openai(
    client, url: str, snippet: dict | None, log
) -> dict | None:
    """Ask OpenAI whether the URL is a travel site. Returns parsed JSON or None.

    Works even when the page couldn't be fetched (snippet=None) — the LLM can
    still classify well-known domains by URL alone.
    """
    title = snippet.get("title", "") if snippet else ""
    meta_desc = snippet.get("meta_description", "") if snippet else ""
    body = (snippet.get("body_snippet", "") if snippet else "")[:300]

    # Build context string, noting when page content was unavailable
    if not snippet or (not title and not meta_desc and len(body.strip()) < 30):
        content_note = (
            "(Page content could not be retrieved — site may require JavaScript "
            "or blocked the request. Judge based on the URL/domain name.)"
        )
    else:
        content_note = ""

    prompt = f"""Analyze this website and determine if it is a travel-related site.

URL: {url}
Title: {title}
Meta description: {meta_desc}
Body snippet: {body}
{content_note}

Respond in JSON with these fields:
- is_travel_site: boolean
- name: string (human-readable site name)
- travel_categories: list of strings from ["flights", "hotels", "car_rental", "vacation_rental", "trains", "cruises", "itinerary", "price_comparison", "packages", "activities"]
- confidence: float 0-1
- reasoning: string (one sentence)"""

    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
            max_tokens=300,
        )
        return json.loads(resp.choices[0].message.content)
    except Exception as e:
        log.warning("OpenAI verification failed for %s: %s", url, e)
        return None


# ── Search ───────────────────────────────────────────────────────────────────


def search_ddg(queries: list[str], max_results: int, log) -> list[dict]:
    """Run DuckDuckGo searches and return raw result dicts."""
    all_results = []
    ddgs = DDGS()
    for query in queries:
        log.info("Searching DDG: %s", query)
        try:
            results = list(ddgs.text(query, max_results=max_results))
            for r in results:
                r["_source_query"] = query
            all_results.extend(results)
        except Exception as e:
            log.warning("DDG search failed for '%s': %s", query, e)
        time.sleep(1)  # rate limit
    return all_results


# ── Main pipeline ────────────────────────────────────────────────────────────


def discover_sites(
    max_results: int = 10,
    skip_search: bool = False,
    verbose: bool = False,
) -> DiscoverySummary:
    log = setup_logging(verbose)
    ensure_output_dir()
    client = get_openai_client()

    # Collect candidate URLs (domain -> info)
    candidates: dict[str, dict] = {}

    # 1. Seed sites
    for seed in SEED_SITES:
        domain = domain_from_url(seed["url"])
        candidates[domain] = {
            "url": normalize_url(seed["url"]),
            "name": seed["name"],
            "source": "seed",
        }
    log.info("Added %d seed sites", len(SEED_SITES))

    # 2. DDG search
    if not skip_search:
        raw_results = search_ddg(SEARCH_QUERIES, max_results, log)
        for r in raw_results:
            href = r.get("href") or r.get("link", "")
            if not href:
                continue
            domain = domain_from_url(href)
            if domain not in candidates:
                candidates[domain] = {
                    "url": normalize_url(href),
                    "name": r.get("title", domain),
                    "source": f"search:{r.get('_source_query', '')}",
                }
        log.info("Total unique candidates after search: %d", len(candidates))
    else:
        log.info("Skipping DDG search (--skip-search)")

    total_candidates = len(candidates)

    # Load already-verified domains from previous runs
    verified: list[DiscoveredSite] = []
    already_done: set[str] = set()
    if DISCOVERED_SITES_PATH.exists():
        try:
            existing = DiscoverySummary.model_validate_json(DISCOVERED_SITES_PATH.read_text())
            verified = list(existing.sites)
            already_done = {s.domain for s in verified}
            log.info("Resuming — %d domains already verified", len(already_done))
        except Exception:
            pass

    # 3. Verify each candidate — CAPTCHA sites are queued, not blocked
    captcha_domains: dict[str, dict] = {}  # domain -> info for retry

    def _verify_one(domain: str, info: dict, label: str) -> None:
        url = info["url"]
        log.info("%s Verifying %s", label, url)

        snippet = fetch_page_snippet(url)
        if snippet is None:
            log.debug("  Could not fetch %s, will verify by URL alone", url)

        result = verify_site_with_openai(client, url, snippet, log)
        if result is None:
            already_done.add(domain)
            return

        is_travel = result.get("is_travel_site", False)
        confidence = result.get("confidence", 0.0)

        if is_travel and confidence >= 0.6:
            site = DiscoveredSite(
                url=url,
                domain=domain,
                name=result.get("name", info["name"]),
                source=info["source"],
                travel_categories=result.get("travel_categories", []),
                verification_reasoning=result.get("reasoning", ""),
                confidence=confidence,
                discovered_at=datetime.utcnow(),
            )
            verified.append(site)
            log.info("  ✓ Verified: %s (%.0f%% confidence)", site.name, confidence * 100)
        else:
            log.debug("  ✗ Rejected: is_travel=%s confidence=%.2f", is_travel, confidence)

        already_done.add(domain)

        # Save incrementally
        summary = DiscoverySummary(
            total_candidates=total_candidates,
            verified_count=len(verified),
            sites=verified,
            generated_at=datetime.utcnow(),
        )
        DISCOVERED_SITES_PATH.write_text(summary.model_dump_json(indent=2))

    # Pass 1: verify all candidates, CAPTCHAs get queued silently
    for i, (domain, info) in enumerate(candidates.items(), 1):
        if domain in already_done:
            log.debug("[%d/%d] Already verified %s, skipping", i, total_candidates, domain)
            continue
        _verify_one(domain, info, f"[{i}/{total_candidates}]")
        # If this domain wasn't added to already_done, it hit a CAPTCHA
        if domain not in already_done:
            captcha_domains[domain] = info
            log.info("  ⏭ Queued for CAPTCHA batch (%s)", domain)
        time.sleep(0.5)

    # Pass 2: if any CAPTCHAs were queued, batch-prompt user and retry
    captcha_urls = get_captcha_queue()
    if captcha_urls:
        log.info("%d sites blocked by CAPTCHAs — prompting user", len(captcha_urls))
        prompt_for_captchas()

        for domain, info in captcha_domains.items():
            if domain in already_done:
                continue
            # Retry fetch after user solved CAPTCHAs
            url = info["url"]
            resp = retry_after_captcha(url)
            if resp is not None:
                soup = BeautifulSoup(resp.text, "html.parser")
                title = soup.title.string.strip() if soup.title and soup.title.string else ""
                meta_desc = ""
                meta_tag = soup.find("meta", attrs={"name": "description"})
                if meta_tag and meta_tag.get("content"):
                    meta_desc = meta_tag["content"].strip()
                body_text = soup.body.get_text(separator=" ", strip=True)[:500] if soup.body else ""
                snippet = {"title": title, "meta_description": meta_desc, "body_snippet": body_text}
            else:
                snippet = None

            _verify_one(domain, info, f"[retry]")
            time.sleep(0.5)

    log.info(
        "Done! %d/%d sites verified. Saved to %s",
        len(verified),
        total_candidates,
        DISCOVERED_SITES_PATH,
    )
    return DiscoverySummary(
        total_candidates=total_candidates,
        verified_count=len(verified),
        sites=verified,
        generated_at=datetime.utcnow(),
    )


# ── CLI ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Discover travel sites")
    parser.add_argument(
        "--max-results", type=int, default=20, help="Max results per DDG query (default: 20)"
    )
    parser.add_argument(
        "--skip-search", action="store_true", help="Skip DDG search, use seed list only"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    discover_sites(
        max_results=args.max_results,
        skip_search=args.skip_search,
        verbose=args.verbose,
    )
