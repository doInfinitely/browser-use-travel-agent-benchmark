import base64
import json
import logging

import anthropic

from src.config import settings
from src.models.task import BenchmarkTask
from src.models.result import CriterionResult, VerificationResult, Verdict

logger = logging.getLogger(__name__)

JUDGE_SYSTEM_PROMPT = """\
You are an independent judge evaluating whether a browser automation agent \
successfully completed a travel-related task. You will be given:
1. The task description and success criteria
2. Screenshots from the agent's browser session (the last few steps)
3. The agent's final reported result
4. URLs the agent visited
5. Any errors encountered

Evaluate each criterion and provide your assessment as JSON with this exact schema:
{
  "verdict": "pass" | "partial" | "fail",
  "score": <float 0.0 to 1.0>,
  "reasoning": "<brief overall assessment>",
  "criteria_results": [
    {
      "criterion": "<the criterion text>",
      "met": true | false,
      "reasoning": "<why this criterion was/wasn't met>"
    }
  ]
}

Scoring guide:
- 1.0: All criteria fully met
- 0.7-0.9: Most criteria met, minor issues
- 0.4-0.6: Some criteria met, significant gaps
- 0.1-0.3: Few criteria met, major failures
- 0.0: No criteria met or complete failure

Verdict rules:
- "pass": score >= 0.7
- "partial": 0.3 <= score < 0.7
- "fail": score < 0.3

Be strict but fair. The agent must have actually performed the actions, \
not just claimed to. Use the screenshots as primary evidence.\
"""


class ClaudeJudge:
    """Independent verifier that uses Claude to judge task completion."""

    def __init__(self) -> None:
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self.model = settings.judge_model

    async def verify(
        self,
        task: BenchmarkTask,
        screenshot_paths: list[str],
        final_result: str | None,
        urls_visited: list[str],
        errors: list[str],
    ) -> VerificationResult:
        content = self._build_message_content(
            task, screenshot_paths, final_result, urls_visited, errors
        )

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2048,
                system=JUDGE_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": content}],
            )

            response_text = response.content[0].text
            return self._parse_response(response_text, task)
        except Exception as e:
            logger.error(f"Verification failed for {task.task_id}: {e}")
            return VerificationResult(
                verdict=Verdict.FAIL,
                score=0.0,
                reasoning=f"Verification error: {e}",
                criteria_results=[
                    CriterionResult(
                        criterion=c,
                        met=False,
                        reasoning="Could not verify due to judge error",
                    )
                    for c in task.expected_outcome.criteria
                ],
            )

    def _build_message_content(
        self,
        task: BenchmarkTask,
        screenshot_paths: list[str],
        final_result: str | None,
        urls_visited: list[str],
        errors: list[str],
    ) -> list[dict]:
        content: list[dict] = []

        task_text = (
            f"## Task\n"
            f"**ID:** {task.task_id}\n"
            f"**Name:** {task.name}\n"
            f"**Description:** {task.description}\n\n"
            f"## Expected Outcome\n"
            f"{task.expected_outcome.description}\n\n"
            f"## Success Criteria\n"
        )
        for i, criterion in enumerate(task.expected_outcome.criteria, 1):
            task_text += f"{i}. {criterion}\n"

        task_text += f"\n## Agent's Final Result\n{final_result or '(no result reported)'}\n"
        task_text += f"\n## URLs Visited\n"
        for url in urls_visited:
            task_text += f"- {url}\n"
        if not urls_visited:
            task_text += "(none)\n"

        if errors:
            task_text += f"\n## Errors Encountered\n"
            for err in errors:
                task_text += f"- {err}\n"

        content.append({"type": "text", "text": task_text})

        # Add the last 3 screenshots as images
        last_screenshots = screenshot_paths[-3:] if screenshot_paths else []
        for i, path in enumerate(last_screenshots):
            try:
                with open(path, "rb") as f:
                    img_data = base64.b64encode(f.read()).decode("utf-8")
                content.append({
                    "type": "text",
                    "text": f"\n### Screenshot {i + 1} of {len(last_screenshots)} (from final steps)",
                })
                content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": img_data,
                    },
                })
            except Exception as e:
                logger.warning(f"Could not load screenshot {path}: {e}")

        if not last_screenshots:
            content.append({
                "type": "text",
                "text": "\n(No screenshots available)",
            })

        content.append({
            "type": "text",
            "text": "\nPlease evaluate the task completion and respond with JSON only.",
        })

        return content

    def _parse_response(
        self, response_text: str, task: BenchmarkTask
    ) -> VerificationResult:
        # Extract JSON from response (may be wrapped in markdown code block)
        text = response_text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last lines (code fence)
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines)

        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            logger.error(f"Failed to parse judge response as JSON: {response_text[:200]}")
            return VerificationResult(
                verdict=Verdict.FAIL,
                score=0.0,
                reasoning=f"Failed to parse judge response",
                criteria_results=[
                    CriterionResult(
                        criterion=c,
                        met=False,
                        reasoning="Could not parse judge response",
                    )
                    for c in task.expected_outcome.criteria
                ],
            )

        criteria_results = [
            CriterionResult(
                criterion=cr.get("criterion", ""),
                met=cr.get("met", False),
                reasoning=cr.get("reasoning", ""),
            )
            for cr in data.get("criteria_results", [])
        ]

        verdict_str = data.get("verdict", "fail")
        try:
            verdict = Verdict(verdict_str)
        except ValueError:
            verdict = Verdict.FAIL

        return VerificationResult(
            verdict=verdict,
            score=max(0.0, min(1.0, float(data.get("score", 0.0)))),
            reasoning=data.get("reasoning", ""),
            criteria_results=criteria_results,
        )
