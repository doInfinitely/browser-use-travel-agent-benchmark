from src.models.result import BenchmarkReport, TaskResult, Verdict


class TerminalReporter:
    """Formats and prints benchmark results to the terminal."""

    VERDICT_SYMBOLS = {
        Verdict.PASS: "\033[92mPASS\033[0m",
        Verdict.PARTIAL: "\033[93mPART\033[0m",
        Verdict.FAIL: "\033[91mFAIL\033[0m",
    }

    def print_task_result(self, result: TaskResult) -> None:
        v = result.verification
        if v:
            symbol = self.VERDICT_SYMBOLS.get(v.verdict, "????")
            score_str = f"{v.score:.2f}"
        else:
            symbol = "\033[91m????\033[0m"
            score_str = "N/A"

        timeout_str = " [TIMEOUT]" if result.timed_out else ""
        print(
            f"  [{symbol}] {result.task.task_id:<25} "
            f"score={score_str}  "
            f"time={result.duration_seconds:>6.1f}s"
            f"{timeout_str}"
        )

        if v:
            for cr in v.criteria_results:
                met_str = "\033[92m+\033[0m" if cr.met else "\033[91m-\033[0m"
                print(f"         {met_str} {cr.criterion}")

    def print_report(self, report: BenchmarkReport) -> None:
        width = 70

        print()
        print("=" * width)
        print("  BENCHMARK REPORT")
        print("=" * width)
        print(f"  Run ID:     {report.run_id}")
        print(f"  Tasks:      {report.total_tasks}")
        print(f"  Duration:   {report.total_duration_seconds:.1f}s")
        print()

        # Per-task results
        print("-" * width)
        print("  TASK RESULTS")
        print("-" * width)
        for result in report.results:
            self.print_task_result(result)
        print()

        # Category summaries
        print("-" * width)
        print("  CATEGORY SUMMARY")
        print("-" * width)
        for cat in report.category_summaries:
            cat_name = cat.category.value.upper().replace("_", " ")
            print(
                f"  {cat_name:<22} "
                f"avg={cat.average_score:.2f}  "
                f"pass={cat.passed} partial={cat.partial} fail={cat.failed}"
            )
        print()

        # Difficulty breakdown
        if report.by_difficulty:
            print("-" * width)
            print("  DIFFICULTY BREAKDOWN")
            print("-" * width)
            for diff, score in sorted(report.by_difficulty.items(), key=lambda x: x[0].value):
                print(f"  {diff.value:<10} avg_score={score:.2f}")
            print()

        # Overall
        print("=" * width)
        pass_pct = report.pass_rate * 100
        score_pct = report.overall_score * 100
        print(f"  OVERALL SCORE:  {score_pct:.1f}%")
        print(f"  PASS RATE:      {pass_pct:.1f}%")
        print("=" * width)
        print()
