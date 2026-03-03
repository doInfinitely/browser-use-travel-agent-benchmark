#!/usr/bin/env python3
"""CLI entry point for the browser-use travel agent benchmark."""

import argparse
import asyncio
import logging
import sys
from datetime import datetime, timezone

from src.config import settings
from src.models.task import TaskCategory
from src.reporting.report import ReportGenerator
from src.reporting.terminal import TerminalReporter
from src.runner.benchmark_runner import BenchmarkRunner
from src.tasks.registry import TaskRegistry


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Browser-use Travel Agent Benchmark",
    )
    parser.add_argument(
        "--category",
        type=str,
        choices=[c.value for c in TaskCategory],
        help="Run tasks from a specific category only",
    )
    parser.add_argument(
        "--task-ids",
        nargs="+",
        type=str,
        help="Run specific task(s) by ID",
    )
    parser.add_argument(
        "--list-tasks",
        action="store_true",
        help="List all available tasks and exit",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Run browser in visible (non-headless) mode",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help="Max concurrent tasks (default: 3)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    return parser.parse_args()


async def run_benchmark(args: argparse.Namespace) -> None:
    registry = TaskRegistry()

    if args.list_tasks:
        registry.list_tasks()
        return

    # Determine which tasks to run
    if args.task_ids:
        tasks = registry.get_by_ids(args.task_ids)
    elif args.category:
        category = TaskCategory(args.category)
        tasks = registry.get_by_category(category)
    else:
        tasks = registry.all_tasks

    if not tasks:
        print("No tasks to run.")
        return

    if args.concurrency:
        settings.max_concurrency = args.concurrency

    print(f"Running {len(tasks)} task(s) (max {settings.max_concurrency} concurrent)...\n")

    headless = not args.no_headless
    runner = BenchmarkRunner(headless=headless)
    reporter = TerminalReporter()
    report_gen = ReportGenerator()

    started_at = datetime.now(timezone.utc)
    results = await runner.run_tasks(tasks)

    # Build and save report
    report = report_gen.build_report(results, started_at)
    report_path = report_gen.save_report(report)

    # Print results
    reporter.print_report(report)
    print(f"Report saved to: {report_path}")


def main() -> None:
    args = parse_args()

    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    try:
        asyncio.run(run_benchmark(args))
    except KeyboardInterrupt:
        print("\nBenchmark interrupted.")
        sys.exit(1)


if __name__ == "__main__":
    main()
