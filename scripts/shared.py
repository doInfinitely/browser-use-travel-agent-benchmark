"""Shared utilities for the site discovery / context / task-generation pipeline."""

import logging
import re
import sys
import time
import webbrowser
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

# ── Path constants ───────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUTS_DIR = PROJECT_ROOT / "outputs" / "sites"
DISCOVERED_SITES_PATH = OUTPUTS_DIR / "discovered_sites.json"
SITE_CONTEXTS_PATH = OUTPUTS_DIR / "site_contexts.json"
GENERATED_TASKS_PATH = OUTPUTS_DIR / "generated_tasks.json"


def ensure_output_dir() -> Path:
    """Create and return the sites output directory."""
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUTS_DIR


def get_openai_client() -> OpenAI:
    """Load API key from .env and return an OpenAI client. Fails fast if missing."""
    load_dotenv(PROJECT_ROOT / ".env")

    import os

    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        print("ERROR: OPENAI_API_KEY is not set in .env", file=sys.stderr)
        sys.exit(1)
    return OpenAI(api_key=api_key)


def setup_logging(verbose: bool = False) -> logging.Logger:
    """Configure and return a logger for pipeline scripts."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    return logging.getLogger("pipeline")


# ── CAPTCHA / bot-wall detection ─────────────────────────────────────────────

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def looks_like_captcha(resp: requests.Response) -> bool:
    """Detect CAPTCHA / bot-block pages from an HTTP response.

    Strategy: first extract visible text. If there's substantial content (>200
    chars) AND a 200 status, the page loaded fine — even if it embeds anti-bot
    scripts for future challenges. Only flag pages that are *actively* blocking.
    """
    text = resp.text
    lower = text.lower()

    # Extract visible text (strip scripts/styles/noscript)
    soup = BeautifulSoup(text, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    visible_text = soup.get_text(separator=" ", strip=True)
    visible_len = len(visible_text)

    # If we got a 200 with substantial visible content, it's not blocked
    if resp.status_code == 200 and visible_len > 200:
        return False

    # 1. Non-200 status codes that indicate blocking
    if resp.status_code in (403, 429, 503):
        return True

    # 2. Title-based detection
    title_match = re.search(r"<title[^>]*>(.*?)</title>", lower, re.DOTALL)
    if title_match:
        title = title_match.group(1).strip()
        block_titles = [
            "bot or not",
            "access denied",
            "attention required",
            "just a moment",        # Cloudflare
            "please wait",
            "security check",
            "pardon our interruption",
            "are you a robot",
            "you have been blocked",
        ]
        if any(bt in title for bt in block_titles):
            return True

    # 3. Known WAF challenge pages (only match when the page IS the challenge,
    #    not when scripts are merely embedded on a working page)
    challenge_page_markers = [
        # Cloudflare challenge page
        "cf_chl_opt",
        "/cdn-cgi/challenge-platform/",
        "window._cf_chl_opt",
        # AWS WAF challenge page
        "awswafcookiedomainlist",
        "/challenge.js",
        # DataDome interstitial
        "captcha-delivery.com",
        "geo.captcha-delivery.com",
        # PerimeterX block page
        "px-captcha",
        "window._pxAppId",
    ]
    # Only check markers when visible content is thin (the page is mostly a challenge)
    if visible_len < 200 and any(m in lower for m in challenge_page_markers):
        return True

    # 4. Very little visible text = JS-only shell or empty challenge
    if visible_len < 50:
        return True

    # 5. Explicit bot-block phrases in visible text
    block_phrases = [
        "please enable javascript",
        "enable js and disable any ad blocker",
        "verify you are human",
        "are you a robot",
        "please verify you",
        "checking your browser",
        "this process is automatic",
        "bot or not",
    ]
    visible_lower = visible_text.lower()
    if any(phrase in visible_lower for phrase in block_phrases):
        return True

    return False


# Tracks URLs that hit CAPTCHAs so we can batch-prompt later
_captcha_queue: list[str] = []


def get_captcha_queue() -> list[str]:
    """Return the list of URLs that were blocked by CAPTCHAs."""
    return list(_captcha_queue)


def clear_captcha_queue() -> None:
    _captcha_queue.clear()


def prompt_for_captchas() -> None:
    """Open all queued CAPTCHA URLs in the browser and wait for user to solve them."""
    if not _captcha_queue:
        return

    urls = list(_captcha_queue)
    print(f"\n{'='*60}")
    print(f"  {len(urls)} site(s) were blocked by CAPTCHAs:")
    for i, url in enumerate(urls, 1):
        print(f"    {i}. {url}")
    print(f"\n  Opening all in your browser — please solve them.")
    print(f"{'='*60}")
    for url in urls:
        webbrowser.open(url)
        time.sleep(0.3)
    input("\n  Press Enter when you've solved them all → ")
    _captcha_queue.clear()


def fetch_with_captcha_prompt(
    url: str, timeout: float = 5.0
) -> requests.Response | None:
    """Fetch a URL. If CAPTCHA detected, queue it and return None.

    Call prompt_for_captchas() later to batch-solve all blocked sites.
    """
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            allow_redirects=True,
        )
    except Exception:
        return None

    if not looks_like_captcha(resp):
        return resp

    # Queue for batch solving later
    if url not in _captcha_queue:
        _captcha_queue.append(url)
    return None


def retry_after_captcha(url: str, timeout: float = 5.0) -> requests.Response | None:
    """Retry a URL after user solved CAPTCHAs. Trusts the result regardless."""
    try:
        resp = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            allow_redirects=True,
        )
        return resp
    except Exception:
        return None
