import json
import re
import time
from langchain_ollama import ChatOllama

from config import OLLAMA_MODEL, OLLAMA_BASE_URL
from agent.state import AgentState
from agent.prompts.critic_prompt import CRITIC_PROMPT


MAX_JSON_RETRIES = 2


LLM = ChatOllama(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0,
    num_ctx=4096,
)


def _extract_json(text: str):
    """
    Extract the first JSON object from the LLM response.
    """

    text = re.sub(
        r"^```(?:json)?|```$",
        "",
        text.strip(),
        flags=re.MULTILINE,
    )

    match = re.search(r"\{.*\}", text, re.DOTALL)

    if not match:
        raise ValueError("No JSON found.")

    return json.loads(match.group())


def _invoke_json(prompt: str):
    """
    Invoke the critic LLM.

    Automatically retries when invalid JSON is produced.

    Returns
    -------
    (parsed_json, usage_metadata)
    """

    repair_prompt = prompt

    last_error = None

    for attempt in range(MAX_JSON_RETRIES):
        
        response = LLM.invoke(repair_prompt)

        raw = response.content

        usage = getattr(response, "usage_metadata", {}) or {}

        try:
            return _extract_json(raw), usage

        except Exception as e:


            if attempt == MAX_JSON_RETRIES - 1:
                raise

            repair_prompt += """

Your previous response was NOT valid JSON.

Return ONLY valid JSON.

Do not include markdown.

Do not explain anything.
"""
def _build_final_summary(state):
    if state["finished"]:

        summary = []
        summary.append(state["final_summary"])
        summary.append("")
        summary.append("Execution Statistics")
        summary.append("--------------------")
        summary.append(f"Iterations      : {state['iteration']}")
        summary.append(f"Tool Calls      : {state['tool_calls']}")
        summary.append(f"Tests Run       : {state['tests_run']}")
        summary.append(f"Files Read      : {len(state['files_read'])}")
        summary.append(f"Files Modified  : {len(state['files_modified'])}")
        summary.append(
            f"Duration        : {state['duration_seconds']:.2f} sec"
        )

        planner = state.get("planner_token_usage", {})
        executor = state.get("executor_token_usage", {})
        critic = state.get("critic_token_usage", {})

        summary.append("")
        summary.append("Token Usage")
        summary.append("----------------")

        summary.append("Planner")
        summary.append(
            f"  Prompt Tokens     : {planner.get('prompt_tokens', 0)}"
        )
        summary.append(
            f"  Completion Tokens : {planner.get('completion_tokens', 0)}"
        )
        summary.append(
            f"  Total Tokens      : {planner.get('total_tokens', 0)}"
        )

        summary.append("")
        summary.append("Executor")
        summary.append(
            f"  Prompt Tokens     : {executor.get('prompt_tokens', 0)}"
        )
        summary.append(
            f"  Completion Tokens : {executor.get('completion_tokens', 0)}"
        )
        summary.append(
            f"  Total Tokens      : {executor.get('total_tokens', 0)}"
        )

        summary.append("")
        summary.append("Critic")
        summary.append(
            f"  Prompt Tokens     : {critic.get('prompt_tokens', 0)}"
        )
        summary.append(
            f"  Completion Tokens : {critic.get('completion_tokens', 0)}"
        )
        summary.append(
            f"  Total Tokens      : {critic.get('total_tokens', 0)}"
        )

        total_tokens = (
            planner.get("total_tokens", 0)
            + executor.get("total_tokens", 0)
            + critic.get("total_tokens", 0)
        )

        summary.append("")
        summary.append(f"Overall Total Tokens : {total_tokens}")

        if state["files_read"]:
            summary.append("")
            summary.append("Files Read:")

            for f in state["files_read"]:
                summary.append(f"  • {f}")

        if state["files_modified"]:
            summary.append("")
            summary.append("Files Modified:")

            for f in state["files_modified"]:
                summary.append(f"  • {f}")

        if state.get("git_diff_stat"):
            summary.append("")
            summary.append("Git Diff Summary")
            summary.append("----------------")
            summary.append(state["git_diff_stat"])
        state["final_summary"] = "\n".join(summary)


def critic_node(state: AgentState) -> AgentState:

    recent_history = []

    for step in state["history"][-4:]:

        recent_history.append(
            {
                "action": step["action"],
                "observation": step["observation"][:120],
            }
        )

    prompt = CRITIC_PROMPT.format(
        task=state["task"],
        plan=state["plan"],
        history=recent_history,
        summary=state["final_summary"][:500],
        test_output=state["test_output"][:500],
    )

    try:

        report, usage = _invoke_json(prompt)
        print("Critic usage:", usage)

    except Exception:

        usage = {}

        report = {
            "score": 0,
            "success": False,
            "reasoning_quality": 0,
            "tool_efficiency": 0,
            "code_quality": 0,
            "strengths": [],
            "weaknesses": [
                "Could not parse critic output."
            ],
            "recommendations": [],
            "lessons": [],
            "should_store_memory": False,
        }

    state["critic_report"] = report

    score = float(report.get("score", 0))


    # Calibration guard:
    # If tests pass but critic gives an extremely low score,
    # record it but slightly correct obvious inconsistency.
    if state.get("test_passed", False) and score < 3:
        score = 3.0


    # If tests fail but critic gives perfect score,
    # prevent impossible evaluations.
    if not state.get("test_passed", False) and score > 7:
        score = 7.0


    # Final safety clamp.
    score = max(0.0, min(score, 10.0))

    state["critic_score"] = score
    report["score"] = score

    state["reasoning_quality"] = report.get(
        "reasoning_quality", 0
    )

    state["tool_efficiency"] = report.get(
        "tool_efficiency", 0
    )

    state["code_quality"] = report.get(
        "code_quality", 0
    )

    state["lessons"] = report.get(
        "lessons", []
    )

    state["should_store_memory"] = report.get(
        "should_store_memory",
        True,
    )

    # ---------------------------------------
    # Token Usage
    # ---------------------------------------

    state["critic_token_usage"] = {
        "prompt_tokens": usage.get("input_tokens", 0),
        "completion_tokens": usage.get("output_tokens", 0),
        "total_tokens": usage.get("total_tokens", 0),
    }


    # ---------------------------------------
    # Build Feedback
    # ---------------------------------------

    feedback = []

    if report["strengths"]:
        feedback.append("Strengths")
        feedback.extend(
            f"- {x}"
            for x in report["strengths"]
        )
        feedback.append("")

    if report["weaknesses"]:
        feedback.append("Weaknesses")
        feedback.extend(
            f"- {x}"
            for x in report["weaknesses"]
        )
        feedback.append("")

    if report["recommendations"]:
        feedback.append("Recommendations")
        feedback.extend(
            f"- {x}"
            for x in report["recommendations"]
        )

    state["critic_feedback"] = "\n".join(feedback)

    state["improvement_notes"] = state["critic_feedback"]

    # Used by the next execution
    state["next_action_hint"] = state["critic_feedback"]

    _build_final_summary(state)

    # ---------------------------------------
    # Final Total Time
    # ---------------------------------------

    state["duration_seconds"] = (
        state["planning_time"]
        + state["execution_time"]
        + state["critic_time"]
    )


    return state