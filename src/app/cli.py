#!/usr/bin/env python3
"""
Command-line interface for the werewolf log evaluator.

Usage:
    python -m app.werewolf_evaluator.cli /path/to/logs/*.log
    python -m app.werewolf_evaluator.cli /path/to/single_game.log --output results.json
"""

import argparse
import asyncio
import glob
import sys
from pathlib import Path

from .evaluator import WerewolfLogEvaluator
from .llm_clients import ClaudeClient, GeminiClient, OpenAIClient
from .prompts import get_all_criteria, get_criterion_info


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate werewolf game logs using multiple LLMs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Evaluate all .log files in the logs directory
    python -m app.werewolf_evaluator.cli ../logs/*.log

    # Evaluate a single file and save results
    python -m app.werewolf_evaluator.cli game.log --output results.json

    # Use only specific LLMs
    python -m app.werewolf_evaluator.cli game.log --models openai claude

    # Evaluate specific criteria only
    python -m app.werewolf_evaluator.cli game.log --criteria surface_naturalness context_awareness

Environment Variables:
    OPENAI_API_KEY      - API key for OpenAI
    OPENAI_MODEL        - Model to use (default: gpt-4o)
    ANTHROPIC_API_KEY   - API key for Anthropic Claude
    ANTHROPIC_MODEL     - Model to use (default: claude-sonnet-4-20250514)
    GOOGLE_API_KEY      - API key for Google Gemini
    GEMINI_MODEL        - Model to use (default: gemini-1.5-pro)
        """,
    )

    parser.add_argument(
        "log_files",
        nargs="+",
        help="Path(s) to log file(s). Supports glob patterns.",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="Output file path for JSON results.",
    )
    parser.add_argument(
        "--models",
        "-m",
        nargs="+",
        choices=["openai", "claude", "gemini"],
        default=None,
        help="Specify which models to use. Default: all available.",
    )
    parser.add_argument(
        "--criteria",
        "-c",
        nargs="+",
        choices=get_all_criteria(),
        default=None,
        help="Specify which criteria to include in output. Default: all. "
             "Note: All criteria are evaluated in a single API call.",
    )
    parser.add_argument(
        "--list-criteria",
        action="store_true",
        help="List all available evaluation criteria and exit.",
    )
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Suppress detailed output.",
    )
    parser.add_argument(
        "--max-retries",
        "-r",
        type=int,
        default=3,
        help="Maximum retry attempts for incomplete responses (default: 3).",
    )

    return parser.parse_args()


def expand_log_paths(patterns: list[str]) -> list[Path]:
    """Expand glob patterns and validate paths."""
    paths = []
    for pattern in patterns:
        expanded = glob.glob(pattern)
        if not expanded:
            print(f"Warning: No files matched pattern: {pattern}", file=sys.stderr)
        for path_str in expanded:
            path = Path(path_str)
            if path.is_file() and path.suffix == ".log":
                paths.append(path)
            else:
                print(f"Warning: Skipping non-.log file: {path}", file=sys.stderr)
    return paths


def create_clients(model_names: list[str] | None) -> list:
    """Create LLM clients based on specified model names."""
    clients = []

    if model_names is None:
        # Use all available clients
        from .llm_clients import get_all_clients

        return get_all_clients()

    for name in model_names:
        if name == "openai":
            clients.append(OpenAIClient())
        elif name == "claude":
            clients.append(ClaudeClient())
        elif name == "gemini":
            clients.append(GeminiClient())

    return clients


async def main_async(args: argparse.Namespace) -> int:
    """Async main function."""

    # Handle --list-criteria
    if args.list_criteria:
        print("Available evaluation criteria:\n")
        for criterion in get_all_criteria():
            info = get_criterion_info(criterion)
            print(f"  {criterion}:")
            print(f"    Name: {info['name']}")
            print(f"    Description: {info['description']}")
            print()
        return 0

    # Expand and validate log paths
    log_paths = expand_log_paths(args.log_files)
    if not log_paths:
        print("Error: No valid .log files found.", file=sys.stderr)
        return 1

    if not args.quiet:
        print(f"Found {len(log_paths)} log file(s) to evaluate.")

    # Create clients
    try:
        clients = create_clients(args.models)
    except Exception as e:
        print(f"Error creating LLM clients: {e}", file=sys.stderr)
        return 1

    if not clients:
        print(
            "Error: No LLM clients available. Set API keys in environment variables.",
            file=sys.stderr,
        )
        return 1

    if not args.quiet:
        print(f"Using models: {', '.join(c.get_model_name() for c in clients)}")

    # Create evaluator
    evaluator = WerewolfLogEvaluator(
        clients=clients,
        criteria=args.criteria,
        max_retries=args.max_retries,
    )

    # Run evaluation
    if not args.quiet:
        print("\nStarting evaluation...")

    results = await evaluator.evaluate_logs(log_paths)

    # Print summaries
    if not args.quiet:
        for result in results:
            evaluator.print_summary(result)

    # Save results if output path specified
    if args.output:
        evaluator.save_results(results, args.output)
        print(f"\nResults saved to: {args.output}")

    return 0


def main() -> int:
    """Main entry point."""
    args = parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
