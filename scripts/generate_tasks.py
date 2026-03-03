#!/usr/bin/env python3
"""Script 3: Generate diverse BenchmarkTask definitions using OpenAI.

Watches site_contexts.json for new entries. Run alongside the other two scripts —
it will wait for context data to appear, generate tasks as new sites are crawled,
and keep polling until you Ctrl+C.
"""

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from models import GeneratedTasksSummary, SiteContextSummary
from shared import (
    GENERATED_TASKS_PATH,
    SITE_CONTEXTS_PATH,
    ensure_output_dir,
    get_openai_client,
    setup_logging,
)

# Add project root to path so we can import src modules
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.models.task import BenchmarkTask, DifficultyLevel, ExpectedOutcome, TaskCategory

POLL_INTERVAL = 5  # seconds between checks for new contexts

# ── Few-shot examples ────────────────────────────────────────────────────────

FEW_SHOT_EXAMPLES = [
    {
        "task_id": "flight_search_001",
        "name": "Basic One-Way Flight Search on Google Flights",
        "description": (
            "Using Google Flights, search for a one-way flight from San Francisco (SFO) "
            "to New York (JFK) departing on July 15, 2026. Find at least one available "
            "flight and report the airline, departure time, arrival time, and price."
        ),
        "category": "flight_search",
        "difficulty": "easy",
        "start_url": "https://www.google.com/travel/flights",
        "expected_outcome": {
            "description": "Successfully found one-way flights from SFO to JFK on Google Flights",
            "criteria": [
                "Navigated to Google Flights",
                "Entered departure city as San Francisco or SFO",
                "Entered arrival city as New York or JFK",
                "Set the departure date to July 15, 2026",
                "Selected one-way trip",
                "Found at least one flight result with airline, times, and price",
            ],
        },
    },
    {
        "task_id": "flight_search_002",
        "name": "Round-Trip Flight with Filters on Google Flights",
        "description": (
            "On Google Flights, search for a round-trip flight from Los Angeles (LAX) to "
            "London (LHR) departing August 1, 2026 and returning August 15, 2026. Filter "
            "results to show only nonstop flights. Report the cheapest nonstop option with "
            "airline, times, and total price."
        ),
        "category": "flight_search",
        "difficulty": "medium",
        "start_url": "https://www.google.com/travel/flights",
        "expected_outcome": {
            "description": "Found filtered round-trip nonstop flights from LAX to LHR on Google Flights",
            "criteria": [
                "Navigated to Google Flights",
                "Entered LAX as departure and LHR as arrival",
                "Set round-trip dates (Aug 1 - Aug 15, 2026)",
                "Applied nonstop filter",
                "Identified the cheapest nonstop option",
                "Reported airline, departure/arrival times, and total price",
            ],
        },
    },
    {
        "task_id": "hotel_booking_001",
        "name": "Basic Hotel Search on Booking.com",
        "description": (
            "Using Booking.com, search for a hotel in Paris, France for 2 adults checking "
            "in September 10, 2026 and checking out September 14, 2026. Find at least one "
            "available hotel and report the hotel name, star rating, price per night, and location."
        ),
        "category": "hotel_booking",
        "difficulty": "easy",
        "start_url": "https://www.booking.com",
        "expected_outcome": {
            "description": "Successfully found hotels in Paris on Booking.com for the specified dates",
            "criteria": [
                "Navigated to Booking.com",
                "Entered Paris as the destination",
                "Set check-in date to September 10, 2026",
                "Set check-out date to September 14, 2026",
                "Specified 2 adults",
                "Found at least one hotel with name, rating, and price",
            ],
        },
    },
]


# ── Task generation ──────────────────────────────────────────────────────────

VALID_CATEGORIES = {e.value for e in TaskCategory}
VALID_DIFFICULTIES = {e.value for e in DifficultyLevel}


def build_prompt(site_context: dict, task_schema: dict, examples: list[dict]) -> str:
    """Build the generation prompt for OpenAI."""
    examples_json = json.dumps(examples, indent=2)
    schema_json = json.dumps(task_schema, indent=2)

    return f"""You are a benchmark task designer for testing browser automation agents on travel websites.

## Site Information
- URL: {site_context.get('url', '')}
- Name: {site_context.get('name', '')}
- Purpose: {site_context.get('site_purpose', '')}
- Travel Categories: {', '.join(site_context.get('travel_categories', []))}
- Key Features: {', '.join(site_context.get('key_features', []))}
- Booking Types: {', '.join(site_context.get('booking_types', []))}
- Has Search Form: {site_context.get('has_search_form', False)}
- Has Filters: {site_context.get('has_filters', False)}
- Has Price Display: {site_context.get('has_price_display', False)}

## Task Schema (BenchmarkTask)
```json
{schema_json}
```

## Valid Values
- category: one of {list(VALID_CATEGORIES)}
- difficulty: one of {list(VALID_DIFFICULTIES)}

## Example Tasks (few-shot)
```json
{examples_json}
```

## Instructions
Generate 10-15 diverse benchmark tasks for testing a browser-use agent on {site_context.get('name', 'this site')}. Each task should:
1. Explicitly name the site in the description (e.g. "Using Kayak, search for..." or "On Booking.com, find...") so the task is unambiguous about which site to use
2. Use concrete dates in 2026-2027, specific cities/locations, and realistic parameters
3. Have a clear, verifiable expected outcome with 4-7 specific criteria — the first criterion should always confirm the agent navigated to {site_context.get('name', 'the site')}
4. Vary in difficulty (include easy, medium, and hard tasks)
5. Match the site's actual capabilities (booking types, features)
6. Use one of the valid category values listed above
7. Be a realistic task a human user would perform on this site

The start_url for all tasks should be: {site_context.get('url', '')}

Respond with a JSON object containing a "tasks" array of task objects matching the schema above. Each task must have: task_id, name, description, category, difficulty, start_url, expected_outcome (with description and criteria list)."""


def generate_tasks_for_site(
    client,
    site_context: dict,
    task_schema: dict,
    model: str,
    tasks_per_site: int,
    log,
) -> list[dict]:
    """Generate and validate tasks for a single site."""
    prompt = build_prompt(site_context, task_schema, FEW_SHOT_EXAMPLES)

    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7,
            max_tokens=10000,
        )
        raw = json.loads(resp.choices[0].message.content)
    except Exception as e:
        log.warning("OpenAI generation failed for %s: %s", site_context.get("name"), e)
        return []

    raw_tasks = raw.get("tasks", [])
    if not raw_tasks:
        log.warning("No tasks in response for %s", site_context.get("name"))
        return []

    # Validate and normalize
    domain_slug = re.sub(r"[^a-z0-9]", "_", site_context.get("domain", "unknown").lower())
    domain_slug = re.sub(r"_+", "_", domain_slug).strip("_")

    validated: list[dict] = []
    for i, raw_task in enumerate(raw_tasks[:tasks_per_site]):
        try:
            # Normalize enum values
            category = raw_task.get("category", "").lower().strip()
            if category not in VALID_CATEGORIES:
                log.debug("  Invalid category '%s', skipping task", category)
                continue

            difficulty = raw_task.get("difficulty", "").lower().strip()
            if difficulty not in VALID_DIFFICULTIES:
                difficulty = "medium"

            # Build unique task_id
            task_id = f"gen_{domain_slug}_{category}_{i + 1:03d}"

            # Override start_url
            start_url = site_context.get("url", raw_task.get("start_url", ""))

            # Build expected_outcome
            outcome_raw = raw_task.get("expected_outcome", {})
            if not outcome_raw or not outcome_raw.get("criteria"):
                log.debug("  Missing expected_outcome/criteria, skipping task")
                continue

            # Validate by constructing the actual model
            task = BenchmarkTask(
                task_id=task_id,
                name=raw_task.get("name", f"Task {i + 1}"),
                description=raw_task.get("description", ""),
                category=TaskCategory(category),
                difficulty=DifficultyLevel(difficulty),
                start_url=start_url,
                expected_outcome=ExpectedOutcome(
                    description=outcome_raw.get("description", ""),
                    criteria=outcome_raw.get("criteria", []),
                ),
                max_steps=raw_task.get("max_steps"),
                timeout_seconds=raw_task.get("timeout_seconds"),
            )

            # Set defaults if missing
            task_dict = task.model_dump()
            if task_dict["max_steps"] is None:
                if difficulty == "easy":
                    task_dict["max_steps"] = 50
                elif difficulty == "medium":
                    task_dict["max_steps"] = 100
                else:
                    task_dict["max_steps"] = 150
            if task_dict["timeout_seconds"] is None:
                if difficulty == "easy":
                    task_dict["timeout_seconds"] = 300
                elif difficulty == "medium":
                    task_dict["timeout_seconds"] = 600
                else:
                    task_dict["timeout_seconds"] = 900

            validated.append(task_dict)
            log.debug("  Generated: %s (%s/%s)", task.name, category, difficulty)

        except Exception as e:
            log.debug("  Validation failed for task %d: %s", i, e)
            continue

    return validated


# ── Persistence helpers ──────────────────────────────────────────────────────


def load_existing_tasks() -> tuple[GeneratedTasksSummary, set[str]]:
    """Load existing output file. Returns (summary, set of processed domains)."""
    if GENERATED_TASKS_PATH.exists():
        try:
            summary = GeneratedTasksSummary.model_validate_json(
                GENERATED_TASKS_PATH.read_text()
            )
            # Extract domains already processed from task IDs (gen_{domain}_...)
            domains = set()
            for task in summary.tasks:
                tid = task.get("task_id", "")
                # gen_{domain_slug}_{category}_{NNN} — extract domain slug
                parts = tid.split("_")
                if len(parts) >= 3 and parts[0] == "gen":
                    # domain slug is everything between first _ and the category
                    # Easier: track by start_url domain
                    from urllib.parse import urlparse

                    url = task.get("start_url", "")
                    if url:
                        domains.add(urlparse(url).netloc)
            return summary, domains
        except Exception:
            pass
    return GeneratedTasksSummary(), set()


def save_tasks(summary: GeneratedTasksSummary) -> None:
    GENERATED_TASKS_PATH.write_text(summary.model_dump_json(indent=2))


def load_site_contexts() -> SiteContextSummary | None:
    """Try to load site_contexts.json; return None if not available yet."""
    if not SITE_CONTEXTS_PATH.exists():
        return None
    try:
        return SiteContextSummary.model_validate_json(SITE_CONTEXTS_PATH.read_text())
    except Exception:
        return None


# ── Watch loop ───────────────────────────────────────────────────────────────


def generate_tasks(
    tasks_per_site: int = 5,
    model: str = "gpt-4o",
    verbose: bool = False,
) -> None:
    log = setup_logging(verbose)
    ensure_output_dir()
    client = get_openai_client()

    task_schema = BenchmarkTask.model_json_schema()

    # Load already-processed domains from previous runs
    existing, processed_domains = load_existing_tasks()
    all_tasks: list[dict] = list(existing.tasks)
    sites_processed = existing.sites_processed

    if processed_domains:
        log.info("Resuming — %d domains already processed", len(processed_domains))

    log.info("Watching %s for new contexts (Ctrl+C to stop)", SITE_CONTEXTS_PATH)

    try:
        while True:
            contexts_summary = load_site_contexts()
            if contexts_summary is None:
                log.info("Waiting for %s to appear...", SITE_CONTEXTS_PATH.name)
                time.sleep(POLL_INTERVAL)
                continue

            # Find new contexts we haven't generated tasks for
            new_contexts = [
                ctx for ctx in contexts_summary.contexts if ctx.domain not in processed_domains
            ]
            if not new_contexts:
                time.sleep(POLL_INTERVAL)
                continue

            log.info("Found %d new site context(s) to process", len(new_contexts))

            for ctx in new_contexts:
                log.info("Generating tasks for %s (%s)", ctx.name, ctx.url)

                tasks = generate_tasks_for_site(
                    client=client,
                    site_context=ctx.model_dump(),
                    task_schema=task_schema,
                    model=model,
                    tasks_per_site=tasks_per_site,
                    log=log,
                )

                all_tasks.extend(tasks)
                processed_domains.add(ctx.domain)
                sites_processed += 1
                log.info("  Generated %d valid tasks", len(tasks))

                # Save incrementally after each site
                summary = GeneratedTasksSummary(
                    total_tasks=len(all_tasks),
                    sites_processed=sites_processed,
                    tasks=all_tasks,
                    generated_at=datetime.utcnow(),
                )
                save_tasks(summary)
                log.info(
                    "Saved %d total tasks from %d sites to %s",
                    len(all_tasks),
                    sites_processed,
                    GENERATED_TASKS_PATH,
                )

    except KeyboardInterrupt:
        log.info(
            "Stopped. %d tasks from %d sites saved to %s",
            len(all_tasks),
            sites_processed,
            GENERATED_TASKS_PATH,
        )


# ── CLI ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate benchmark tasks for travel sites")
    parser.add_argument(
        "--tasks-per-site", type=int, default=15, help="Max tasks per site (default: 15)"
    )
    parser.add_argument(
        "--model", type=str, default="gpt-4o", help="OpenAI model to use (default: gpt-4o)"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    generate_tasks(
        tasks_per_site=args.tasks_per_site,
        model=args.model,
        verbose=args.verbose,
    )
