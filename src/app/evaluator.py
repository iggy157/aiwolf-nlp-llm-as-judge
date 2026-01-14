"""
Main evaluator for werewolf game logs.

New architecture: Single API call evaluates all 6 criteria at once.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from .llm_clients import BaseLLMClient, get_all_clients
from .log_parser import WerewolfLogParser
from .prompts import (
    SYSTEM_PROMPT,
    get_all_criteria,
    get_criterion_info,
    get_evaluation_prompt,
)


@dataclass
class Violation:
    """A single rule violation."""

    day: str
    speaker: str
    quote: str
    violation_type: str
    why: str


@dataclass
class CriterionResult:
    """Result for a single evaluation criterion."""

    criterion: str
    criterion_name: str
    score: int
    reasoning: str
    evidence: list[str] = field(default_factory=list)
    suggestions: str = ""
    violations: list[Violation] | None = None  # Only for rule_constraint_adherence


@dataclass
class ModelEvaluationResult:
    """Evaluation results from a single model."""

    model_name: str
    game_id: str = ""
    facts_summary: list[str] = field(default_factory=list)
    criteria_results: dict[str, CriterionResult] = field(default_factory=dict)
    average_score: float = 0.0
    error: str | None = None
    raw_response: str = ""


@dataclass
class LogEvaluationResult:
    """Complete evaluation results for a single log file."""

    log_path: str
    game_summary: dict
    model_results: list[ModelEvaluationResult] = field(default_factory=list)
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "log_path": self.log_path,
            "game_summary": self.game_summary,
            "timestamp": self.timestamp,
            "model_results": [
                {
                    "model_name": mr.model_name,
                    "game_id": mr.game_id,
                    "facts_summary": mr.facts_summary,
                    "average_score": mr.average_score,
                    "error": mr.error,
                    "criteria_results": {
                        k: {
                            "score": v.score,
                            "reasoning": v.reasoning,
                            "evidence": v.evidence,
                            "suggestions": v.suggestions,
                            **(
                                {
                                    "violations": [
                                        {
                                            "day": viol.day,
                                            "speaker": viol.speaker,
                                            "quote": viol.quote,
                                            "violation_type": viol.violation_type,
                                            "why": viol.why,
                                        }
                                        for viol in v.violations
                                    ]
                                }
                                if v.violations is not None
                                else {}
                            ),
                        }
                        for k, v in mr.criteria_results.items()
                    },
                }
                for mr in self.model_results
            ],
        }


class WerewolfLogEvaluator:
    """Evaluates werewolf game logs using multiple LLMs."""

    def __init__(
        self,
        clients: list[BaseLLMClient] | None = None,
        criteria: list[str] | None = None,
        max_retries: int = 3,
    ):
        """
        Initialize the evaluator.

        Args:
            clients: List of LLM clients to use. If None, uses all available clients.
            criteria: List of criteria to evaluate. If None, uses all criteria.
                     Note: With the new single-call architecture, all criteria are
                     always evaluated together, but this can filter the output.
            max_retries: Maximum number of retry attempts when response is incomplete.
        """
        self.clients = clients if clients is not None else get_all_clients()
        self.criteria = criteria if criteria is not None else get_all_criteria()
        self.max_retries = max_retries

        if not self.clients:
            raise ValueError(
                "No LLM clients available. Please set at least one API key:\n"
                "  - OPENAI_API_KEY for OpenAI\n"
                "  - ANTHROPIC_API_KEY for Claude\n"
                "  - GOOGLE_API_KEY for Gemini"
            )

    def _normalize_results(self, result: ModelEvaluationResult) -> None:
        """
        Normalize and validate evaluation results for consistency.

        This method:
        1. Recalculates average_score from all 6 criteria
        2. Fixes rule_constraint_adherence score based on violation count
        3. Cleans up invalid violations (e.g., "not a violation" entries)
        """
        # Fix rule_constraint_adherence if present
        if "rule_constraint_adherence" in result.criteria_results:
            rule_result = result.criteria_results["rule_constraint_adherence"]

            # Clean up violations: remove entries that aren't actual violations
            if rule_result.violations is not None:
                # Filter out invalid violations
                valid_violations = [
                    v for v in rule_result.violations
                    if not any(
                        invalid_phrase in (v.why or "").lower()
                        for invalid_phrase in [
                            "違反ではない",
                            "違反に該当しない",
                            "違反なし",
                            "not a violation",
                            "is not a violation",
                        ]
                    )
                    and v.quote  # Must have a quote
                    and v.violation_type  # Must have a type
                ]

                # Also filter out Day2+ violations that use Day1_attack_claim
                valid_violations = [
                    v for v in valid_violations
                    if not (
                        v.violation_type == "Day1_attack_claim"
                        and v.day
                        and not v.day.startswith("Day0")
                        and not v.day.startswith("Day1")
                    )
                ]

                rule_result.violations = valid_violations if valid_violations else []

            # Recalculate score based on violation count V
            violations = rule_result.violations or []
            v_count = len(violations)

            if v_count == 0:
                corrected_score = 5
            elif v_count == 1:
                corrected_score = 4
            elif v_count == 2:
                corrected_score = 3
            elif v_count <= 4:
                corrected_score = 2
            else:
                corrected_score = 1

            rule_result.score = corrected_score

        # Recalculate average_score from all criteria
        valid_scores = [
            cr.score for cr in result.criteria_results.values() if cr.score > 0
        ]
        if valid_scores:
            result.average_score = round(sum(valid_scores) / len(valid_scores), 2)

    def _parse_json_response(self, response: str) -> dict[str, Any]:
        """Parse JSON from LLM response, handling potential formatting issues."""
        # Try to find JSON in the response
        json_match = re.search(r"\{[\s\S]*\}", response)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # If parsing fails, return a default structure
        return {
            "model_name": "LLM-as-Judge",
            "game_id": "",
            "facts_summary": [],
            "average_score": 0.0,
            "criteria_results": {},
        }

    def _is_response_complete(self, parsed: dict[str, Any]) -> bool:
        """
        Check if the parsed response has all required criteria evaluated.

        Returns True if all criteria have valid evaluations (not default/empty).
        """
        criteria_data = parsed.get("criteria_results", {})

        # Check if all required criteria are present
        for criterion in self.criteria:
            if criterion not in criteria_data:
                return False

            crit_result = criteria_data[criterion]

            # Check for signs of incomplete evaluation
            # 1. Missing or empty evidence
            evidence = crit_result.get("evidence", [])
            if not evidence or len(evidence) < 2:
                return False

            # 2. Default/placeholder reasoning
            reasoning = crit_result.get("reasoning", "")
            if not reasoning or "not evaluated" in reasoning.lower():
                return False

            # 3. Missing score
            if "score" not in crit_result:
                return False

        return True

    def _parse_criterion_result(
        self, criterion: str, data: dict[str, Any]
    ) -> CriterionResult:
        """Parse a single criterion result from the response."""
        criterion_info = get_criterion_info(criterion)

        violations = None
        if criterion == "rule_constraint_adherence" and "violations" in data:
            violations = [
                Violation(
                    day=v.get("day", ""),
                    speaker=v.get("speaker", ""),
                    quote=v.get("quote", ""),
                    violation_type=v.get("violation_type", ""),
                    why=v.get("why", ""),
                )
                for v in data.get("violations", [])
            ]

        return CriterionResult(
            criterion=criterion,
            criterion_name=criterion_info["name"],
            score=int(data.get("score", 3)),
            reasoning=data.get("reasoning", ""),
            evidence=data.get("evidence", []),
            suggestions=data.get("suggestions", ""),
            violations=violations,
        )

    def _get_missing_criteria(self, parsed: dict[str, Any]) -> list[str]:
        """Get list of criteria that are missing or incomplete in the response."""
        missing = []
        criteria_data = parsed.get("criteria_results", {})

        for criterion in self.criteria:
            if criterion not in criteria_data:
                missing.append(criterion)
                continue

            crit_result = criteria_data[criterion]
            evidence = crit_result.get("evidence", [])
            reasoning = crit_result.get("reasoning", "")

            if (
                not evidence
                or len(evidence) < 2
                or not reasoning
                or "not evaluated" in reasoning.lower()
                or "score" not in crit_result
            ):
                missing.append(criterion)

        return missing

    async def _evaluate_with_model(
        self,
        client: BaseLLMClient,
        conversation: str,
        log_path: str = "",
    ) -> ModelEvaluationResult:
        """Evaluate all criteria using a single model in one API call with retry."""
        result = ModelEvaluationResult(model_name=client.get_model_name())
        prompt = get_evaluation_prompt(conversation)

        last_error = None
        best_parsed = None
        best_missing_count = len(self.criteria) + 1  # Worst case

        for attempt in range(self.max_retries + 1):
            try:
                response = await client.evaluate(prompt, SYSTEM_PROMPT)
                result.raw_response = response

                parsed = self._parse_json_response(response)
                missing = self._get_missing_criteria(parsed)

                # Track best response (fewest missing criteria)
                if len(missing) < best_missing_count:
                    best_missing_count = len(missing)
                    best_parsed = parsed

                # If complete, use this response
                if not missing:
                    break

                # Log retry attempt
                if attempt < self.max_retries:
                    print(
                        f"  [{client.get_model_name()}] Incomplete response "
                        f"(missing: {missing}), retrying ({attempt + 1}/{self.max_retries})..."
                    )

            except Exception as e:
                last_error = e
                if attempt < self.max_retries:
                    print(
                        f"  [{client.get_model_name()}] Error: {e}, "
                        f"retrying ({attempt + 1}/{self.max_retries})..."
                    )

        # Use best response we got
        if best_parsed is not None:
            parsed = best_parsed

            # Extract top-level fields
            result.game_id = parsed.get("game_id", log_path)
            result.facts_summary = parsed.get("facts_summary", [])

            # Parse criteria results
            criteria_data = parsed.get("criteria_results", {})
            for criterion in self.criteria:
                if criterion in criteria_data:
                    crit_result = criteria_data[criterion]
                    evidence = crit_result.get("evidence", [])
                    reasoning = crit_result.get("reasoning", "")

                    # Only use if actually evaluated
                    if (
                        evidence
                        and len(evidence) >= 2
                        and reasoning
                        and "not evaluated" not in reasoning.lower()
                    ):
                        result.criteria_results[criterion] = (
                            self._parse_criterion_result(criterion, crit_result)
                        )
                        continue

                # Mark as failed evaluation with error
                criterion_info = get_criterion_info(criterion)
                result.criteria_results[criterion] = CriterionResult(
                    criterion=criterion,
                    criterion_name=criterion_info["name"],
                    score=0,  # 0 indicates evaluation failure
                    reasoning=f"EVALUATION_FAILED: Model did not evaluate this criterion after {self.max_retries + 1} attempts",
                    evidence=[],
                    suggestions="",
                )

            # Normalize results: fix violations, recalculate V-based score, recalculate average
            self._normalize_results(result)

            # Add error if some criteria failed
            failed_criteria = [
                c for c, r in result.criteria_results.items() if r.score == 0
            ]
            if failed_criteria:
                result.error = f"Failed to evaluate: {', '.join(failed_criteria)}"

        elif last_error is not None:
            result.error = str(last_error)
        else:
            result.error = "No valid response received"

        return result

    async def evaluate_log(self, log_path: str | Path) -> LogEvaluationResult:
        """
        Evaluate a single log file.

        Args:
            log_path: Path to the log file

        Returns:
            LogEvaluationResult containing evaluations from all models
        """
        import asyncio

        parser = WerewolfLogParser(log_path)
        conversation = parser.get_conversation_text()
        game_summary = parser.get_game_summary()

        result = LogEvaluationResult(
            log_path=str(log_path),
            game_summary=game_summary,
        )

        # Evaluate with all models concurrently
        tasks = [
            self._evaluate_with_model(client, conversation, str(log_path))
            for client in self.clients
        ]
        model_results = await asyncio.gather(*tasks)
        result.model_results = list(model_results)

        return result

    async def evaluate_logs(
        self,
        log_paths: list[str | Path],
    ) -> list[LogEvaluationResult]:
        """
        Evaluate multiple log files.

        Args:
            log_paths: List of paths to log files

        Returns:
            List of LogEvaluationResult for each log file
        """
        import asyncio

        tasks = [self.evaluate_log(path) for path in log_paths]
        return await asyncio.gather(*tasks)

    def save_results(
        self,
        results: LogEvaluationResult | list[LogEvaluationResult],
        output_path: str | Path,
    ) -> None:
        """
        Save evaluation results to a JSON file.

        Args:
            results: Single result or list of results to save
            output_path: Path to save the results
        """
        if isinstance(results, LogEvaluationResult):
            data = results.to_dict()
        else:
            data = [r.to_dict() for r in results]

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def print_summary(self, result: LogEvaluationResult) -> None:
        """Print a summary of evaluation results."""
        print(f"\n{'='*60}")
        print(f"Log File: {result.log_path}")
        print(f"Total Days: {result.game_summary['total_days']}")
        print(f"Total Talks: {result.game_summary['total_talks']}")
        print(f"{'='*60}")

        for model_result in result.model_results:
            print(f"\n--- {model_result.model_name} ---")
            if model_result.error:
                print(f"Error: {model_result.error}")
                continue

            print(f"Average Score: {model_result.average_score:.2f}/5.0")

            if model_result.facts_summary:
                print("\nFacts Summary:")
                for fact in model_result.facts_summary:
                    print(f"  - {fact}")

            for criterion, cr in model_result.criteria_results.items():
                print(f"\n  [{cr.criterion_name}] Score: {cr.score}/5")
                # Truncate reasoning if too long
                reasoning_display = cr.reasoning[:150] + "..." if len(cr.reasoning) > 150 else cr.reasoning
                print(f"    Reasoning: {reasoning_display}")

                if cr.evidence:
                    print(f"    Evidence: {len(cr.evidence)} items")

                if cr.violations:
                    print(f"    Violations: {len(cr.violations)} found")
