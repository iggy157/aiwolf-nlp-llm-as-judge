"""
Main evaluator for werewolf game logs.
"""

import asyncio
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
class CriterionResult:
    """Result for a single evaluation criterion."""

    criterion: str
    criterion_name: str
    score: float
    reasoning: str
    examples: list[str] = field(default_factory=list)
    suggestions: str = ""
    raw_response: str = ""


@dataclass
class ModelEvaluationResult:
    """Evaluation results from a single model."""

    model_name: str
    criteria_results: dict[str, CriterionResult] = field(default_factory=dict)
    average_score: float = 0.0
    error: str | None = None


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
                    "average_score": mr.average_score,
                    "error": mr.error,
                    "criteria_results": {
                        k: {
                            "criterion": v.criterion,
                            "criterion_name": v.criterion_name,
                            "score": v.score,
                            "reasoning": v.reasoning,
                            "examples": v.examples,
                            "suggestions": v.suggestions,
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
    ):
        """
        Initialize the evaluator.

        Args:
            clients: List of LLM clients to use. If None, uses all available clients.
            criteria: List of criteria to evaluate. If None, uses all criteria.
        """
        self.clients = clients if clients is not None else get_all_clients()
        self.criteria = criteria if criteria is not None else get_all_criteria()

        if not self.clients:
            raise ValueError(
                "No LLM clients available. Please set at least one API key:\n"
                "  - OPENAI_API_KEY for OpenAI\n"
                "  - ANTHROPIC_API_KEY for Claude\n"
                "  - GOOGLE_API_KEY for Gemini"
            )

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
            "score": 3,
            "reasoning": response,
            "examples": [],
            "suggestions": "",
        }

    async def _evaluate_criterion(
        self,
        client: BaseLLMClient,
        criterion: str,
        conversation: str,
    ) -> CriterionResult:
        """Evaluate a single criterion using a single client."""
        prompt = get_evaluation_prompt(criterion, conversation)
        criterion_info = get_criterion_info(criterion)

        try:
            response = await client.evaluate(prompt, SYSTEM_PROMPT)
            parsed = self._parse_json_response(response)

            return CriterionResult(
                criterion=criterion,
                criterion_name=criterion_info["name"],
                score=float(parsed.get("score", 3)),
                reasoning=parsed.get("reasoning", ""),
                examples=parsed.get("examples", []),
                suggestions=parsed.get("suggestions", ""),
                raw_response=response,
            )
        except Exception as e:
            return CriterionResult(
                criterion=criterion,
                criterion_name=criterion_info["name"],
                score=0,
                reasoning=f"Error during evaluation: {str(e)}",
                raw_response="",
            )

    async def _evaluate_with_model(
        self,
        client: BaseLLMClient,
        conversation: str,
    ) -> ModelEvaluationResult:
        """Evaluate all criteria using a single model."""
        result = ModelEvaluationResult(model_name=client.get_model_name())

        try:
            # Evaluate all criteria concurrently
            tasks = [
                self._evaluate_criterion(client, criterion, conversation)
                for criterion in self.criteria
            ]
            criterion_results = await asyncio.gather(*tasks)

            # Store results
            for cr in criterion_results:
                result.criteria_results[cr.criterion] = cr

            # Calculate average score (excluding errors with score 0)
            valid_scores = [
                cr.score for cr in criterion_results if cr.score > 0
            ]
            if valid_scores:
                result.average_score = sum(valid_scores) / len(valid_scores)

        except Exception as e:
            result.error = str(e)

        return result

    async def evaluate_log(self, log_path: str | Path) -> LogEvaluationResult:
        """
        Evaluate a single log file.

        Args:
            log_path: Path to the log file

        Returns:
            LogEvaluationResult containing evaluations from all models
        """
        parser = WerewolfLogParser(log_path)
        conversation = parser.get_conversation_text()
        game_summary = parser.get_game_summary()

        result = LogEvaluationResult(
            log_path=str(log_path),
            game_summary=game_summary,
        )

        # Evaluate with all models concurrently
        tasks = [
            self._evaluate_with_model(client, conversation)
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
            for criterion, cr in model_result.criteria_results.items():
                print(f"\n  [{cr.criterion_name}] Score: {cr.score}/5")
                print(f"    {cr.reasoning[:100]}...")
