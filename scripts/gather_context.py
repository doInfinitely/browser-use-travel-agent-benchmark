#!/usr/bin/env python3
"""Script 2: Crawl discovered travel sites to gather context about their features.

Watches discovered_sites.json for new entries. Run alongside discover_sites.py —
it will wait for the file to appear, process sites as they're added, and keep
polling until you Ctrl+C.
"""

import argparse
import json
import re
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from models import (
    DiscoverySummary,
    PageInfo,
    SiteContext,
    SiteContextSummary,
)
from shared import (
    DISCOVERED_SITES_PATH,
    SITE_CONTEXTS_PATH,
    ensure_output_dir,
    fetch_with_captcha_prompt,
    get_captcha_queue,
    prompt_for_captchas,
    retry_after_captcha,
    setup_logging,
)

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

POLL_INTERVAL = 5  # seconds between checks for new sites

# ── robots.txt ───────────────────────────────────────────────────────────────


def fetch_disallowed_paths(base_url: str) -> set[str]:
    """Fetch robots.txt and return a set of disallowed path prefixes."""
    disallowed: set[str] = set()
    try:
        resp = requests.get(
            f"{base_url}/robots.txt",
            headers={"User-Agent": USER_AGENT},
            timeout=5,
        )
        if resp.status_code != 200:
            return disallowed
        current_agent_applies = False
        for line in resp.text.splitlines():
            line = line.strip()
            if line.lower().startswith("user-agent:"):
                agent = line.split(":", 1)[1].strip()
                current_agent_applies = agent == "*"
            elif current_agent_applies and line.lower().startswith("disallow:"):
                path = line.split(":", 1)[1].strip()
                if path:
                    disallowed.add(path)
    except Exception:
        pass
    return disallowed


def is_path_allowed(path: str, disallowed: set[str]) -> bool:
    """Check if a path is allowed by robots.txt rules."""
    for rule in disallowed:
        if path.startswith(rule):
            return False
    return True


# ── Page fetching / extraction ───────────────────────────────────────────────


def fetch_page(url: str) -> BeautifulSoup | None:
    """Fetch a URL and return parsed soup, or None on failure.

    Uses shared CAPTCHA detection — prompts user to solve in browser if needed.
    """
    resp = fetch_with_captcha_prompt(url)
    if resp is None:
        return None
    return BeautifulSoup(resp.text, "html.parser")


def extract_page_info(url: str, soup: BeautifulSoup) -> PageInfo:
    """Extract structured info from a parsed page."""
    title = soup.title.string.strip() if soup.title and soup.title.string else ""

    description = ""
    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        description = meta["content"].strip()

    body_text = soup.body.get_text(separator=" ", strip=True) if soup.body else ""
    body_lower = body_text.lower()

    # Detect features via keyword patterns
    feature_keywords = {
        "search": r"\bsearch\b",
        "book": r"\bbook(ing)?\b",
        "compare": r"\bcompar(e|ison)\b",
        "filter": r"\bfilter\b",
        "sort": r"\bsort\b",
        "review": r"\breview\b",
        "map": r"\bmap\b",
        "calendar": r"\bcalendar\b",
        "price alert": r"\bprice\s*alert\b",
    }
    features = [
        name for name, pattern in feature_keywords.items() if re.search(pattern, body_lower)
    ]

    # Detect forms
    forms_detected: list[str] = []
    for form in soup.find_all("form"):
        labels = []
        for label in form.find_all("label"):
            text = label.get_text(strip=True)
            if text:
                labels.append(text[:50])
        for inp in form.find_all("input"):
            placeholder = inp.get("placeholder", "")
            if placeholder:
                labels.append(placeholder[:50])
        form_desc = ", ".join(labels[:5]) if labels else "unnamed form"
        forms_detected.append(form_desc)

    # Extract nav links (same domain only, deduped)
    nav_links: list[str] = []
    seen_hrefs: set[str] = set()
    base_domain = urlparse(url).netloc
    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        full_url = urljoin(url, href)
        parsed = urlparse(full_url)
        if parsed.netloc == base_domain and full_url not in seen_hrefs:
            seen_hrefs.add(full_url)
            nav_links.append(full_url)
        if len(nav_links) >= 20:
            break

    return PageInfo(
        url=url,
        title=title,
        description=description,
        features=features,
        forms_detected=forms_detected[:10],
        nav_links=nav_links,
    )


# ── Aggregation helpers ──────────────────────────────────────────────────────

PRICE_PATTERN = re.compile(r"(\$|USD|EUR|£|¥)\s*[\d,]+\.?\d*|\d+[\.,]\d{2}\s*(USD|EUR|GBP)")


def aggregate_context(
    base_url: str,
    domain: str,
    name: str,
    categories: list[str],
    pages: list[PageInfo],
) -> SiteContext:
    """Build a SiteContext from multiple crawled pages."""
    all_features: set[str] = set()
    all_forms: list[str] = []
    has_search = False
    has_filters = False
    has_price = False
    booking_types: set[str] = set()

    for page in pages:
        all_features.update(page.features)
        all_forms.extend(page.forms_detected)

        if "search" in page.features:
            has_search = True
        if "filter" in page.features or "sort" in page.features:
            has_filters = True

        # Check forms for search-like labels
        for form_desc in page.forms_detected:
            fl = form_desc.lower()
            if any(kw in fl for kw in ("search", "where", "destination", "from", "to")):
                has_search = True
            if any(kw in fl for kw in ("date", "check-in", "check-out", "depart", "return")):
                has_search = True

    # Detect price display from page descriptions / titles
    for page in pages:
        combined = f"{page.title} {page.description}"
        if PRICE_PATTERN.search(combined):
            has_price = True
            break

    # Infer booking types from categories
    category_to_booking = {
        "flights": "flights",
        "hotels": "hotels",
        "car_rental": "car_rental",
        "vacation_rental": "vacation_rental",
        "trains": "trains",
        "cruises": "cruises",
        "packages": "packages",
        "activities": "activities",
    }
    for cat in categories:
        if cat in category_to_booking:
            booking_types.add(category_to_booking[cat])

    # Infer purpose
    if "price_comparison" in categories or "compare" in all_features:
        purpose = "price comparison and meta-search"
    elif "vacation_rental" in categories:
        purpose = "vacation rental marketplace"
    elif booking_types:
        purpose = f"booking platform for {', '.join(sorted(booking_types))}"
    else:
        purpose = "travel information and search"

    return SiteContext(
        url=base_url,
        domain=domain,
        name=name,
        travel_categories=categories,
        site_purpose=purpose,
        key_features=sorted(all_features),
        booking_types=sorted(booking_types),
        has_search_form=has_search,
        has_filters=has_filters,
        has_price_display=has_price,
        sample_pages=pages,
        crawl_timestamp=datetime.utcnow(),
    )


# ── Crawl a single site ─────────────────────────────────────────────────────


def crawl_site(site, max_pages: int, log) -> SiteContext:
    """Crawl one discovered site and return its SiteContext."""
    log.info("Crawling %s (%s)", site.name, site.url)

    disallowed = fetch_disallowed_paths(site.url)
    log.debug("  %d disallowed paths from robots.txt", len(disallowed))

    pages_crawled: list[PageInfo] = []
    visited: set[str] = set()
    queue: deque[str] = deque([site.url])

    while queue and len(pages_crawled) < max_pages:
        current_url = queue.popleft()
        if current_url in visited:
            continue
        visited.add(current_url)

        parsed_path = urlparse(current_url).path
        if not is_path_allowed(parsed_path, disallowed):
            log.debug("  Skipping disallowed path: %s", parsed_path)
            continue

        soup = fetch_page(current_url)
        if soup is None:
            log.debug("  Failed to fetch %s", current_url)
            continue

        page_info = extract_page_info(current_url, soup)
        pages_crawled.append(page_info)
        log.debug("  Crawled: %s (%s)", page_info.title or "(no title)", current_url)

        for link in page_info.nav_links:
            if link not in visited:
                queue.append(link)

        time.sleep(1)  # rate limit within site

    ctx = aggregate_context(
        base_url=site.url,
        domain=site.domain,
        name=site.name,
        categories=site.travel_categories,
        pages=pages_crawled,
    )
    log.info(
        "  Done: %d pages, features=%s, search=%s, filters=%s",
        len(pages_crawled),
        ctx.key_features,
        ctx.has_search_form,
        ctx.has_filters,
    )
    return ctx


# ── Persistence helpers ──────────────────────────────────────────────────────


def load_existing_contexts() -> SiteContextSummary:
    """Load existing output file, or return empty summary."""
    if SITE_CONTEXTS_PATH.exists():
        try:
            return SiteContextSummary.model_validate_json(SITE_CONTEXTS_PATH.read_text())
        except Exception:
            pass
    return SiteContextSummary()


def save_contexts(summary: SiteContextSummary) -> None:
    SITE_CONTEXTS_PATH.write_text(summary.model_dump_json(indent=2))


def load_discovered_sites(path: Path) -> DiscoverySummary | None:
    """Try to load discovered_sites.json; return None if not available yet."""
    if not path.exists():
        return None
    try:
        return DiscoverySummary.model_validate_json(path.read_text())
    except Exception:
        return None


# ── Watch loop ───────────────────────────────────────────────────────────────


def gather_context(
    input_path: str | None = None,
    max_pages: int = 5,
    verbose: bool = False,
) -> None:
    log = setup_logging(verbose)
    ensure_output_dir()

    path = Path(input_path) if input_path else DISCOVERED_SITES_PATH

    # Load already-processed domains from previous runs
    existing = load_existing_contexts()
    processed_domains: set[str] = {ctx.domain for ctx in existing.contexts}
    contexts: list[SiteContext] = list(existing.contexts)

    if processed_domains:
        log.info("Resuming — %d domains already processed", len(processed_domains))

    log.info("Watching %s for new sites (Ctrl+C to stop)", path)

    try:
        while True:
            discovery = load_discovered_sites(path)
            if discovery is None:
                log.info("Waiting for %s to appear...", path.name)
                time.sleep(POLL_INTERVAL)
                continue

            # Find new sites we haven't processed
            new_sites = [s for s in discovery.sites if s.domain not in processed_domains]
            if not new_sites:
                time.sleep(POLL_INTERVAL)
                continue

            log.info("Found %d new site(s) to crawl", len(new_sites))

            captcha_sites = []
            for site in new_sites:
                ctx = crawl_site(site, max_pages, log)
                # If no pages crawled (CAPTCHA), queue for batch — don't save
                if not ctx.sample_pages:
                    captcha_sites.append(site)
                    log.info("  ⏭ No pages crawled (likely CAPTCHA), queued for batch")
                    continue

                contexts.append(ctx)
                processed_domains.add(site.domain)

                # Save incrementally after each site
                summary = SiteContextSummary(
                    total_sites=len(contexts),
                    contexts=contexts,
                    generated_at=datetime.utcnow(),
                )
                save_contexts(summary)
                log.info(
                    "Saved %d total contexts to %s", len(contexts), SITE_CONTEXTS_PATH
                )

                time.sleep(2)  # rate limit between sites

            # Batch-solve CAPTCHAs if any
            captcha_urls = get_captcha_queue()
            if captcha_urls:
                prompt_for_captchas()
                for site in captcha_sites:
                    log.info("[retry] Re-crawling %s after CAPTCHA solve", site.name)
                    ctx = crawl_site(site, max_pages, log)
                    # Only save if we actually got pages this time
                    if not ctx.sample_pages:
                        log.info("  Still no pages for %s, skipping", site.name)
                        processed_domains.add(site.domain)
                        continue
                    contexts.append(ctx)
                    processed_domains.add(site.domain)
                    summary = SiteContextSummary(
                        total_sites=len(contexts),
                        contexts=contexts,
                        generated_at=datetime.utcnow(),
                    )
                    save_contexts(summary)
                    time.sleep(2)
            else:
                # No CAPTCHAs to solve — mark captcha sites as done so we
                # don't retry them every poll cycle
                for site in captcha_sites:
                    processed_domains.add(site.domain)

    except KeyboardInterrupt:
        log.info("Stopped. %d site contexts saved to %s", len(contexts), SITE_CONTEXTS_PATH)


# ── CLI ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gather context from discovered travel sites")
    parser.add_argument("--input", type=str, default=None, help="Path to discovered_sites.json")
    parser.add_argument(
        "--max-pages", type=int, default=5, help="Max pages to crawl per site (default: 5)"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    gather_context(
        input_path=args.input,
        max_pages=args.max_pages,
        verbose=args.verbose,
    )
