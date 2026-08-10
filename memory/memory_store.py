import json
import os
import math
from datetime import datetime
import uuid
from langchain_ollama import OllamaEmbeddings
from memory.reflection import (
    infer_strategy_name,
    infer_description,
    merge_tool_sequence,
    merge_unique,
    update_confidence,
    decay_confidence,
    sequence_efficiency,
    build_strategy_embedding_text,
)

MEMORY_FILE = os.path.join(
    os.path.dirname(__file__),
    "memory.json",
)

EMBEDDER = OllamaEmbeddings(
    model="nomic-embed-text",
)

STRATEGY_MATCH_THRESHOLD = 0.82

def normalize_list(values):
    """
    Convert LLM generated lists into safe strings.
    """

    if not isinstance(values, list):
        return []

    result = []

    for item in values:
        if isinstance(item, dict):
            result.append(json.dumps(item))
        else:
            result.append(str(item))

    return result


def load_memories():
    """
    Load all stored memories.

    Also normalize legacy critic scores that were stored
    as percentages (e.g. 100 instead of 10).
    """

    if not os.path.exists(MEMORY_FILE):
        return []

    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        try:
            memories = json.load(f)
            print(f"[Memory] Total strategies: {len(memories)}")

            for s in memories:
                print(
                    s["strategy_name"],
                    s["success_count"],
                    s["failure_count"]
                )
        except Exception:
            return []

    changed = False

    for memory in memories:

        memory.setdefault("strategy_id", str(uuid.uuid4()))
        if "strategy_name" not in memory:
            memory["strategy_name"] = "General Strategy"
            changed = True
        memory.setdefault("description", "")
        memory.setdefault("repository", "")
        memory.setdefault("representative_tasks", [])
        memory.setdefault("tool_sequence", [])
        memory.setdefault("common_files", [])
        memory.setdefault("lessons", [])
        memory.setdefault("recommendations", [])
        memory.setdefault("confidence", 0.5)
        memory.setdefault("success_count", 0)
        memory.setdefault("failure_count", 0)
        memory.setdefault("usage_count", 0)
        memory.setdefault("embedding", [])

    if changed:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(memories, f, indent=4)

    return memories

def prune_memories(memories):
    """
    Keep one entry per strategy and limit total size.
    """

    unique = {}

    for strategy in memories:
        unique[strategy["strategy_id"]] = strategy

    memories = list(unique.values())

    memories.sort(
        key=lambda x: (
            x.get("confidence", 0),
            x.get("success_count", 0),
        ),
        reverse=True,
    )

    return memories[:100]

def build_memory_text(memory):
    """
    Convert a memory into searchable text.
    """

    return "\n".join(

        [
            memory.get("strategy_name",""),

            memory.get("description",""),

            " ".join(
                memory.get(
                    "representative_tasks",
                    []
                )
            ),

            " ".join(
                memory.get(
                    "common_files",
                    []
                )
            ),

            " ".join(
                memory.get(
                    "tool_sequence",
                    []
                )
            ),

            " ".join(
                memory.get(
                    "lessons",
                    []
                )
            ),
        ]
    )


def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))

    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))

    if norm_a == 0 or norm_b == 0:
        return 0

    return dot / (norm_a * norm_b)

def find_similar_strategy(memories, state):

    from pathlib import Path
    from memory.reflection import infer_strategy_name

    current = str(Path(state["repo_path"]).resolve())
    deterministic_name = infer_strategy_name(state)

    # -----------------------------------------------------------
    # Primary match: infer_strategy_name is a deterministic
    # keyword-bucket function -- same repo + same bucket name
    # IS the same strategy, no ambiguity. This avoids relying on
    # embedding similarity for a decision that's already exact.
    # -----------------------------------------------------------

    name_matches = [
        strategy
        for strategy in memories
        if strategy.get("strategy_name") == deterministic_name
    ]

    if name_matches:

        name_matches.sort(
            key=lambda s: (
                s.get("success_count", 0),
                s.get("usage_count", 0),
            ),
            reverse=True,
        )

        return name_matches[0]

    # -----------------------------------------------------------
    # Fallback: semantic similarity, for legacy strategies saved
    # under an older naming scheme (names not produced by the
    # current infer_strategy_name), so they can still be found
    # and eventually phased out rather than silently duplicated.
    # -----------------------------------------------------------

    query = EMBEDDER.embed_query(
        "\n".join([
            deterministic_name,
            state["task"],
        ])
    )
    best = None
    best_score = 0.0

    for strategy in memories:

        if not strategy.get("embedding"):
            strategy["embedding"] = EMBEDDER.embed_query(
                build_strategy_embedding_text(strategy)
            )
        score = cosine_similarity(
            query,
            strategy["embedding"],
        )

        if score > best_score:
            best = strategy
            best_score = score

    if best_score >= STRATEGY_MATCH_THRESHOLD:
        return best

    return None

def save_memory(state):
    """
    Save one execution into persistent memory.

    """

    report = state.get("critic_report", {})

    memories = load_memories()
    existing_strategy = find_similar_strategy(
        memories,
        state,
    )

    

    strategy = {
        "timestamp": datetime.now().isoformat(),

        "strategy_id": (
            existing_strategy["strategy_id"]
            if existing_strategy
            else str(uuid.uuid4())
        ),

        "strategy_name": infer_strategy_name(state),

        "description": infer_description(state),

        "repository": state["repo_path"],

        "representative_tasks": [
            state["task"]
        ],

        "tool_sequence": list(
            state.get(
                "tool_sequence",
                state.get("tools_used", [])
            )
        ),

        "common_files": sorted(
            list(
                set(
                    state.get("files_modified", [])
                )
            )
        ),

        "lessons": normalize_list(
            report.get("lessons", [])
        ),

        "recommendations": normalize_list(
            report.get("recommendations", [])
        ),

        "confidence": update_confidence(
            1 if state.get("test_passed") else 0,
            0 if state.get("test_passed") else 1,
        ),

        "success_count":
            1 if state.get("test_passed") else 0,

        "failure_count":
            0 if state.get("test_passed") else 1,

        "usage_count":
            existing_strategy.get("usage_count",0)
            if existing_strategy
            else 0,

        "avg_iterations": state.get("iteration", 0),

        "iteration_samples": 1,

        "embedding": []
    }
    if not state.get("should_store_memory", True):
        return



    if existing_strategy:

        existing_strategy["representative_tasks"] = merge_unique(
            existing_strategy.get("representative_tasks", []),
            [state.get("task", "")]
        )

        existing_strategy["common_files"] = merge_unique(
            existing_strategy.get("common_files", []),
            state.get("files_modified", []),
        )

        existing_strategy["tool_sequence"] = merge_tool_sequence(
            existing_strategy.get("tool_sequence", []),
            state.get(
                "tool_sequence",
                state.get("tools_used", [])
            ),
        )

        existing_strategy["lessons"] = merge_unique(
            existing_strategy.get("lessons", []),
            normalize_list(report.get("lessons", [])),
        )

        existing_strategy["recommendations"] = merge_unique(
            existing_strategy.get("recommendations", []),
            normalize_list(
                report.get("recommendations", [])
            ),
        )
        if len(infer_description(state)) > len(existing_strategy["description"]):
            existing_strategy["description"] = infer_description(state)



        if state["test_passed"]:
            existing_strategy["success_count"] += 1
        else:
            existing_strategy["failure_count"] += 1


        existing_strategy["confidence"] = update_confidence(
            existing_strategy["success_count"],
            existing_strategy["failure_count"],
        )

        prev_samples = existing_strategy.get("iteration_samples", 0)
        prev_avg = existing_strategy.get("avg_iterations", 0)

        new_samples = prev_samples + 1
        existing_strategy["avg_iterations"] = (
            (prev_avg * prev_samples + state.get("iteration", 0))
            / new_samples
        )
        existing_strategy["iteration_samples"] = new_samples

        existing_strategy["timestamp"] = datetime.now().isoformat()

        existing_strategy["embedding"] = EMBEDDER.embed_query(
            build_strategy_embedding_text(existing_strategy)
        )

    else:

        strategy["embedding"] = EMBEDDER.embed_query(
            build_strategy_embedding_text(strategy)
        )

        memories.append(strategy)

    memories = prune_memories(memories)

    with open(
        MEMORY_FILE,
        "w",
        encoding="utf-8",
    ) as f:
        
        json.dump(
            memories,
            f,
            indent=4,
        )

def search_memory(task, repo_path, top_k=5):
    """
    Retrieve memories using semantic similarity plus execution quality.
    """

    memories = load_memories()

    if not memories:
        return []
    query_embedding = EMBEDDER.embed_query(
        build_strategy_embedding_text({
            "strategy_name": infer_strategy_name({"task": task}),
            "description": "",
            "representative_tasks": [task],
            "tool_sequence": [],
            "common_files": [],
            "lessons": [],
        })
    )

    updated = False
    memory_changed = False
    ranked = []

    query_words = set(task.lower().split())

    for memory in memories:
        if memory["success_count"] == 0:
            continue
        from pathlib import Path
        stored_repo = str(Path(memory.get("repository", "")).resolve())
        current_repo = str(Path(repo_path).resolve())

        if stored_repo == current_repo:
            repository_bonus = 0.30
        else:
            repository_bonus = -0.30

        if "embedding" not in memory:
            memory["embedding"] = EMBEDDER.embed_query(
                build_strategy_embedding_text(memory)
            )
            updated = True

        semantic = cosine_similarity(
            query_embedding,
            memory["embedding"],
        )

        print(
            f"{memory['strategy_name']} "
            f"semantic={semantic:.3f}"
        )


        task_words = set()

        for t in memory.get(
            "representative_tasks",
            []
        ):
            task_words |= set(
                t.lower().split()
            )

        overlap = len(query_words & task_words)

        keyword_score = overlap / max(
            len(query_words),
            1,
        )

        confidence = decay_confidence(
            memory["confidence"],
            memory.get("last_used") or memory.get("timestamp"),
        )


        times_succeeded = memory.get(
            "success_count",
            0,
        )

        times_failed = memory.get(
            "failure_count",
            0,
        )

        # Reliability score based on historical success/failure
        total_runs = max(
            times_succeeded + times_failed,
            1,
        )

        reliability = times_succeeded / total_runs

        # Penalize memories that repeatedly fail.
        # Penalty is capped so useful memories are not discarded forever.
        failure_penalty = min(
            0.20,
            0.05 * times_failed,
        )

        efficiency = sequence_efficiency(
            memory.get("tool_sequence", [])
        )

        recency_bonus = 0

        if memory.get("timestamp"):
            try:
                age_days = (
                    datetime.now()
                    - datetime.fromisoformat(
                        memory["timestamp"]
                    )
                ).days

                recency_bonus = max(
                    0,
                    1 - age_days / 30,
                ) * 0.05

            except Exception:
                pass

        final_score = (
            repository_bonus
            + 0.40 * semantic
            + 0.10 * keyword_score
            + 0.20 * confidence
            + 0.10 * reliability
            + 0.10 * efficiency
            + 0.10 * recency_bonus
            - failure_penalty
        )

        ranked.append(
            (
                final_score,
                semantic,
                reliability,
                failure_penalty,
                memory,
            )
        )
    ranked.sort(
        key=lambda x: x[0],
        reverse=True,
    )

    results = []

    seen = set()

    for (
        score,
        semantic,
        reliability,
        failure_penalty,
        memory,
    ) in ranked:

        task_name = memory["strategy_name"]

        if task_name in seen:
            continue

        seen.add(task_name)

        if semantic < 0.25:
            continue

        memory["retrieval_score"] = round(score, 3)
        memory["reliability"] = round(reliability, 2)
        memory["failure_penalty"] = round(failure_penalty, 2)

        memory["usage_count"] = (
            memory.get("usage_count", 0) + 1
        )

        print(
            f"[Memory] Retrieved strategy "
            f"'{memory['strategy_name']}'"
            f"(usage_count={memory['usage_count']})"
        )

        memory["last_used"] = (
            datetime.now().isoformat()
        )

        memory_changed = True

        results.append(memory)

        if len(results) >= top_k:
            break

    if updated or memory_changed:
        with open(
            MEMORY_FILE,
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(
                memories,
                f,
                indent=4,
            )
    return results

def select_best_strategy(memories):
    """
    Select the best reusable debugging strategy from retrieved memories.
    """

    if not memories:
        return None

    ranked = sorted(
        memories,
        key=lambda m: (
            m["retrieval_score"],
            m["confidence"],
            m["success_count"],
        ),
        reverse=True,
    )

    best = ranked[0]
    best["selected"] = True
    return {
        "strategy_id": best["strategy_id"],
        "strategy_name": best["strategy_name"],
        "description": best["description"],
        "representative_tasks": best["representative_tasks"],
        "tool_sequence": best["tool_sequence"],
        "common_files": best["common_files"],
        "confidence": best["confidence"],
        "lessons": best["lessons"],
        "recommendations": best["recommendations"],
        "avg_iterations": best.get("avg_iterations"),
    }



def update_memory_feedback(strategy_id, success):

    memories = load_memories()

    for memory in memories:

        if memory["strategy_id"] != strategy_id:
            continue

        if success:
            memory["success_count"] += 1
        else:
            memory["failure_count"] += 1

        memory["confidence"] = update_confidence(
            memory["success_count"],
            memory["failure_count"],
        )

        memory["timestamp"] = datetime.now().isoformat()

        memory["embedding"] = EMBEDDER.embed_query(
            build_strategy_embedding_text(memory)
        )

        break

    with open(MEMORY_FILE, "w") as f:
        json.dump(memories, f, indent=4)