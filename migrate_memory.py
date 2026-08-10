"""
migrate_memory.py

One-off cleanup script.

Merges duplicate / legacy-named strategy entries in memory.json into
a single entry per (repository, deterministic strategy_name), using
the same merge logic save_memory() already relies on.

Run once:
    python migrate_memory.py

It backs up the original file to memory.json.bak before writing.
"""

import json
import shutil
from pathlib import Path

from memory.reflection import (
    infer_strategy_name,
    merge_tool_sequence,
    merge_unique,
    update_confidence,
    build_strategy_embedding_text,
)
from memory.memory_store import MEMORY_FILE, EMBEDDER


def load_raw_memories():
    if not Path(MEMORY_FILE).exists():
        raise FileNotFoundError(f"No memory file at {MEMORY_FILE}")

    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def group_key(strategy):
    """
    Group by resolved repository path + the CURRENT deterministic
    name that would be produced for this strategy's own content.
    """

    repo = str(Path(strategy.get("repository", "")).resolve())

    fake_state = {
        "task": " ".join(strategy.get("representative_tasks", [])),
        "files_modified": strategy.get("common_files", []),
    }

    name = infer_strategy_name(fake_state)

    return (repo, name)


def merge_group(strategies):
    """
    Merge a list of strategies belonging to the same group into one.
    Keeps the oldest strategy_id so any historical references stay
    valid, and combines all counts/lists using existing merge rules.
    """

    strategies = sorted(strategies, key=lambda s: s.get("timestamp", ""))

    base = strategies[0]

    merged = dict(base)

    total_success = 0
    total_failure = 0
    total_usage = 0
    weighted_iter_sum = 0.0
    weighted_iter_samples = 0

    for s in strategies:

        merged["representative_tasks"] = merge_unique(
            merged.get("representative_tasks", []),
            s.get("representative_tasks", []),
        )

        merged["common_files"] = merge_unique(
            merged.get("common_files", []),
            s.get("common_files", []),
        )

        merged["tool_sequence"] = merge_tool_sequence(
            merged.get("tool_sequence", []),
            s.get("tool_sequence", []),
        )

        merged["lessons"] = merge_unique(
            merged.get("lessons", []),
            s.get("lessons", []),
        )

        merged["recommendations"] = merge_unique(
            merged.get("recommendations", []),
            s.get("recommendations", []),
        )

        total_success += s.get("success_count", 0)
        total_failure += s.get("failure_count", 0)
        total_usage += s.get("usage_count", 0)

        samples = s.get("iteration_samples", 0)
        avg = s.get("avg_iterations", 0)

        if samples:
            weighted_iter_sum += avg * samples
            weighted_iter_samples += samples

        if len(s.get("description", "")) > len(merged.get("description", "")):
            merged["description"] = s.get("description", "")

    merged["success_count"] = total_success
    merged["failure_count"] = total_failure
    merged["usage_count"] = total_usage
    merged["confidence"] = update_confidence(total_success, total_failure)

    if weighted_iter_samples:
        merged["avg_iterations"] = weighted_iter_sum / weighted_iter_samples
        merged["iteration_samples"] = weighted_iter_samples

    # Rename to the current deterministic name so future runs match it.
    fake_state = {
        "task": " ".join(merged.get("representative_tasks", [])),
        "files_modified": merged.get("common_files", []),
    }
    merged["strategy_name"] = infer_strategy_name(fake_state)

    merged["timestamp"] = max(
        s.get("timestamp", "") for s in strategies
    )

    # Force re-embedding since content changed.
    merged["embedding"] = EMBEDDER.embed_query(
        build_strategy_embedding_text(merged)
    )

    return merged


def main():

    memories = load_raw_memories()

    print(f"Loaded {len(memories)} strategies.")

    groups = {}

    for strategy in memories:
        key = group_key(strategy)
        groups.setdefault(key, []).append(strategy)

    merged_memories = []

    for key, group in groups.items():

        if len(group) == 1:
            merged_memories.append(group[0])
            continue

        print(
            f"Merging {len(group)} entries into "
            f"'{group_key(group[0])[1]}' for repo {key[0]}"
        )

        merged_memories.append(merge_group(group))

    print(f"Result: {len(merged_memories)} strategies "
          f"(was {len(memories)}).")

    backup_path = str(MEMORY_FILE) + ".bak"
    shutil.copy(MEMORY_FILE, backup_path)
    print(f"Backup saved to {backup_path}")

    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(merged_memories, f, indent=4)

    print("memory.json updated.")


if __name__ == "__main__":
    main()