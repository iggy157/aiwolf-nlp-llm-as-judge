"""
Werewolf Game Log Evaluator

This module provides evaluation of werewolf game logs using multiple LLMs.
"""

from .evaluator import WerewolfLogEvaluator
from .log_parser import WerewolfLogParser
from .llm_clients import OpenAIClient, ClaudeClient, GeminiClient

__all__ = [
    "WerewolfLogEvaluator",
    "WerewolfLogParser",
    "OpenAIClient",
    "ClaudeClient",
    "GeminiClient",
]
