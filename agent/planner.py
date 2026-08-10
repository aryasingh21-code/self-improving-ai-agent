import os

from langchain_ollama import ChatOllama
import json
from config import OLLAMA_MODEL, OLLAMA_BASE_URL, IGNORE_DIRS
from agent.prompts import PLANNER_PROMPT
from memory.memory_store import (
    search_memory,
    select_best_strategy,
)

def _repo_listing(repo_path: str, max_entries: int = 60) -> str:
    """Cheap, dependency-free directory listing so the planner has some context."""
    entries = []
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        rel_root = os.path.relpath(root, repo_path)
        for f in files:
            if rel_root == ".":
                entries.append(f)
            else:
                entries.append(os.path.join(rel_root, f))
        if len(entries) >= max_entries:
            break
    if not entries:
        return "(repo appears to be empty)"
    return "\n".join(sorted(entries)[:max_entries])




def make_plan(task: str, repo_path: str):
    """
    Returns:
        plan,
        repo_listing,
        token_usage
    """
    memories = search_memory(task, repo_path,)
    strategies = memories or []
    best_strategy = None

    strategy_context = "No reusable strategies found."

    if strategies:

        lines = []

        lines.append("TOP RETRIEVED STRATEGIES")
        lines.append("------------------------")

        for i, strategy in enumerate(strategies, start=1):

            lines.append(f"{i}.")
            lines.append(f"Strategy: {strategy['strategy_name']}")
            lines.append(
                f"Retrieval Score: {strategy['retrieval_score']:.3f}"
            )

            lines.append(
                f"Confidence: {strategy['confidence']:.2f}"
            )
            lines.append(
                f"Reliability: {strategy['reliability']:.2f}"
            )

            lines.append(
                f"Successes: {strategy['success_count']}  "
                f"Failures: {strategy['failure_count']}"
            )

            if strategy.get("common_files"):
                lines.append(
                    "Files: "
                    + ", ".join(strategy["common_files"])
                )

            if strategy.get("representative_tasks"):
                lines.append("Representative Tasks:")

                for t in strategy["representative_tasks"][:3]:
                    lines.append(f"- {t}")

            if strategy.get("tool_sequence"):
                lines.append(
                    "Tool Sequence: "
                    + " -> ".join(strategy["tool_sequence"])
                )
            if strategy.get("description"):
                lines.append(f"Description: {strategy['description']}")

            if strategy.get("lessons"):
                lines.append("Lessons:")

                for lesson in strategy["lessons"][:2]:
                    lines.append(f"- {lesson}")

            if strategy.get("recommendations"):
                lines.append("Recommendations:")

                for rec in strategy["recommendations"][:2]:
                    lines.append(f"- {rec}")

            lines.append("")

        strategy_context = "\n".join(lines)

    llm = ChatOllama(
        model=OLLAMA_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=0,
        num_ctx=8192,
    )

    listing = _repo_listing(repo_path)

    prompt = PLANNER_PROMPT.format(
        task=task,
        repo_path=repo_path,
        repo_listing=listing,
        strategy_context=strategy_context,
    )
    print("\n================ MEMORY CONTEXT ================\n")
    print(strategy_context)
    print("\n===============================================\n")

    response = llm.invoke(prompt)

    content = response.content.strip()

    if content.startswith("```"):
        content = content.replace("```json", "")
        content = content.replace("```", "")
        content = content.strip()

    planner_json = json.loads(content)
    planner_json.setdefault("observed_evidence", [])
    planner_json.setdefault("relevant_files", [])
    planner_json["planner_relevant_files"] = planner_json["relevant_files"]
    planner_json.setdefault("reasoning", "")
    planner_json.setdefault("planner_confidence", 0.0)
    planner_json.setdefault("plan", [])

    # Persist planner grounding for executor.
    planner_json["planner_evidence"] = planner_json["observed_evidence"]
    
    if planner_json["planner_confidence"] >= 0.70:
        planner_json["planner_reasoning"] = planner_json["reasoning"]
    else:
        planner_json["planner_reasoning"] = (
            "Planner confidence is low. "
            "Treat the root cause as unknown and gather evidence "
            "using tool outputs before making any diagnosis."
        )
    plan = planner_json.get("plan", [])

    if not plan:
        planner_json["planner_next_action"] = ""

    else:
        first = plan[0].lower()

        if "run" in first and "test" in first:
            planner_json["planner_next_action"] = "run_tests"

        elif "read" in first:
            planner_json["planner_next_action"] = "read_file"

        elif "search" in first:
            planner_json["planner_next_action"] = "search_code"

        elif "patch" in first or "modify" in first:
            planner_json["planner_next_action"] = "write_file"

        else:
            planner_json["planner_next_action"] = first 
    chosen_index = planner_json.get("selected_strategy_index", 1)

    usage = getattr(response, "usage_metadata", {}) or {}

    token_usage = {
        "prompt_tokens": usage.get("input_tokens", 0),
        "completion_tokens": usage.get("output_tokens", 0),
        "total_tokens": usage.get("total_tokens", 0),
    }

    chosen_strategy = None

    confidence = float(planner_json.get("planner_confidence", 0.0))

    if confidence < 0.7:
        print("[Planner] Low confidence. Evidence collection required.")

    try:
        idx = int(chosen_index)

        if 1 <= idx <= len(strategies):
            chosen_strategy = strategies[idx - 1]

    except Exception:
        pass

    # Fallback if the planner returns an invalid index
    if chosen_strategy is None and strategies:
        chosen_strategy = select_best_strategy(strategies)

    memory_reused = (
        planner_json.get("used_memory", False)
        and chosen_strategy is not None
        and planner_json.get("planner_confidence",0) >= 0.9
    )

    planner_json["memory_reused"] = memory_reused
    planner_json["chosen_strategy"] = (
        chosen_strategy["strategy_name"]
        if chosen_strategy
        else None
    )

    return (
        planner_json,
        listing,
        token_usage,
        strategy_context,
        strategies,
        chosen_strategy,
        memory_reused,
    )







