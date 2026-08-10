"""
reflection.py

Utilities for converting individual executions into reusable
debugging strategies.

This module is intentionally independent from memory storage.
"""

import json
import re
from langchain_ollama import ChatOllama

from config import (
    OLLAMA_MODEL,
    OLLAMA_BASE_URL,
)


llm = ChatOllama(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0,
)


def normalize_list(values):
    """
    Convert LLM outputs into clean string lists.
    """

    if not isinstance(values, list):
        return []

    cleaned = []

    for item in values:

        if isinstance(item, dict):
            cleaned.append(json.dumps(item))

        else:
            cleaned.append(str(item).strip())

    return list(dict.fromkeys(cleaned))


def infer_strategy_name(state):
    task = state["task"].lower()

    files = " ".join(state.get("files_modified", [])).lower()

    if "api" in task or "api.py" in files:
        return "API Status Code Fix"

    if "parser" in task or "parser.py" in files:
        return "Parser Conversion Fix"

    if "cli" in task or "cli.py" in files:
        return "CLI Flag Parsing Fix"

    if (
        "calc" in files
        or "calculator" in files
        or "add" in task
        or "multiply" in task
    ):
        return "Arithmetic Function Fix"

    if "test" in task:
        return "General Test Failure Fix"

    return "General Debugging Strategy"

def infer_description(state):
    """
    Generate one sentence describing the strategy.
    """

    prompt = f"""
Describe this debugging strategy in one sentence.

Task:
{state["task"]}

Root Cause:
{state.get("root_cause","")}

Fix:
{state.get("fix_applied","")}

Return only one sentence.
"""

    try:

        response = llm.invoke(prompt)

        return response.content.strip()

    except Exception:

        return "General reusable debugging workflow."


def merge_tool_sequence(old, new):
    """
    Merge two tool sequences while preserving order.

    Example

    old:
    run_tests
    read_file
    edit_file

    new:
    run_tests
    grep
    edit_file

    becomes

    run_tests
    read_file
    grep
    edit_file
    """

    merged = []

    for tool in old + new:

        if tool not in merged:
            merged.append(tool)

    return merged


def merge_unique(old, new):
    """
    Merge two lists while removing duplicates.
    """

    return list(dict.fromkeys(old + new))


def update_confidence(success_count, failure_count):
    """
    Bayesian estimate of confidence.

    Prevents confidence jumping to 1.0 after one success.
    """

    return (
        success_count + 1
    ) / (
        success_count
        + failure_count
        + 2
    )


def decay_confidence(base_confidence, last_used_iso, half_life_days=60):
    """
    Apply time-based decay to a strategy's confidence.

    A strategy not used in `half_life_days` loses half its
    "distance above neutral" (0.5). This lets confidence decay
    toward uncertainty over time without ever going negative or
    below a floor, and without needing new success/failure data.

    If last_used_iso is missing or unparseable, no decay is applied
    (treat as freshly used).
    """

    if not last_used_iso:
        return base_confidence

    from datetime import datetime

    try:
        last_used = datetime.fromisoformat(last_used_iso)
    except Exception:
        return base_confidence

    age_days = (datetime.now() - last_used).days

    if age_days <= 0:
        return base_confidence

    decay_factor = 0.5 ** (age_days / half_life_days)

    neutral = 0.5

    decayed = neutral + (base_confidence - neutral) * decay_factor

    return round(decayed, 4)

def sequence_efficiency(tool_sequence):
    """
    Score how efficient a tool sequence is: shorter and less
    repetitive sequences score closer to 1.0, bloated or
    repeat-heavy sequences score lower.

    Example:
        [run_tests, read_file, write_file, run_tests] -> high score
        [run_tests, read_file, read_file, write_file,
         search_code, search_code, run_tests] -> lower score
    """

    if not tool_sequence:
        return 0.5

    length = len(tool_sequence)
    unique = len(set(tool_sequence))

    # Repetition ratio: 1.0 means no repeats, lower means lots of
    # repeated tool calls (a sign of a strategy that struggled).
    repetition_ratio = unique / length

    # Length penalty: sequences longer than ~5 steps (the canonical
    # run_tests -> read -> write -> run_tests -> finish shape) start
    # losing score. Capped so it never goes negative.
    ideal_length = 5
    length_penalty = max(0.0, (length - ideal_length) / 10)

    score = repetition_ratio - length_penalty

    return round(max(0.0, min(1.0, score)), 4)


def build_strategy_embedding_text(strategy):
    """
    Text used for embedding search.
    """

    return "\n".join(

        [
            strategy.get("strategy_name", ""),
            strategy.get("description", ""),
            " ".join(
                strategy.get(
                    "representative_tasks",
                    [],
                )
            ),
            " ".join(
                strategy.get(
                    "common_files",
                    [],
                )
            ),
            " ".join(
                strategy.get(
                    "tool_sequence",
                    [],
                )
            ),
            " ".join(
                strategy.get(
                    "lessons",
                    [],
                )
            ),
        ]

    )
    
