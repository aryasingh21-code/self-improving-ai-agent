from langgraph.graph import StateGraph, END
import time
from agent.state import AgentState
from agent.planner import make_plan
from agent.executor import executor_node
from agent.critic import critic_node

from logs.execution_logger import log_execution

from memory.memory_store import (
    save_memory,
    update_memory_feedback,
)
def planner_node(state: AgentState) -> AgentState:
    """
    Generate the execution plan.
    """

    (
        planner_output,
        repo_listing,
        planner_usage,
        strategy_context,
        retrieved_strategies,
        strategy,
        memory_reused,
    ) = make_plan(
        state["task"],
        state["repo_path"],
    )


    # ---------------- Planner Output ---------------- #

    state["plan"] = "\n".join(
        f"{i+1}. {step}"
        for i, step in enumerate(planner_output["plan"])
    )

    state["repo_listing"] = repo_listing

    state["planner_token_usage"] = planner_usage


    # ---------------- Memory Context ---------------- #

    state["strategy_context"] = strategy_context

    state["memory_context"] = strategy_context

    state["retrieved_memories"] = retrieved_strategies

    state["memory_retrieved"] = (
        len(retrieved_strategies) > 0
    )

    state["planner_relevant_files"] = (
        planner_output.get("planner_relevant_files", [])
    )

    # ---------------- Strategy ---------------- #

    state["selected_strategy"] = strategy

    state["selected_strategy_name"] = (
        strategy["strategy_name"]
        if strategy
        else None
    )


    state["memory_reused"] = memory_reused

    if strategy:
        state["adopted_strategy_id"] = (
            strategy["strategy_id"]
        )


    # ---------------- Planner Reasoning ---------------- #

    state["planner_used_memory"] = (
        planner_output.get("used_memory", False)
    )

    state["strategy_reasoning"] = (
        planner_output.get("strategy_reasoning", "")
    )


    # ---------------- NEW FIELDS FOR EXECUTOR ---------------- #

    state["planner_evidence"] = planner_output.get(
        "planner_evidence",
        planner_output.get("observed_evidence", [])
    )

    # NEW
    state["planner_relevant_files"] = (
        planner_output.get("planner_relevant_files", [])
    )

    state["planner_relevant_files"] = planner_output.get(
        "planner_relevant_files",
        planner_output.get("relevant_files", [])
    )

    state["planner_reasoning"] = planner_output.get(
        "planner_reasoning",
        planner_output.get("reasoning", "")
    )

    state["planner_confidence"] = planner_output.get(
        "planner_confidence",
        0.0
    )

    state["planner_next_action"] = planner_output.get(
        "planner_next_action",
        "run_tests"
    )

    print(
        "Planner Usage:",
        state["planner_token_usage"]
    )

    print(
        "memory_retrieved =",
        state["memory_retrieved"]
    )

    print(
        "memory_reused =",
        state["memory_reused"]
    )


    return state

def logger_node(state):
    """
    Update previous memories, save the new memory,
    then log the execution.
    """

    if state.get("adopted_strategy_id"):

        update_memory_feedback(
            state.get("adopted_strategy_id"),
            state["critic_score"],
        )

    save_memory(state)

    log_execution(state)

    return state

def should_continue(state: AgentState) -> str:
    """
    Decide the next node.
    """

    if state["finished"]:
        return "critic"

    if state["iteration"] >= state["max_iterations"]:

        state["finished"] = True

        if not state["final_summary"]:
            state["final_summary"] = (
                "Stopped after reaching the maximum number of iterations."
            )

        return "critic"

    return "continue"


def critic_wrapper(state: AgentState):

    state["critic_start"] = time.perf_counter()

    state = critic_node(state)

    state["critic_end"] = time.perf_counter()

    state["critic_time"] = (
        state["critic_end"] - state["critic_start"]
    )

    return state

def planner_wrapper(state: AgentState):

    state["planning_start"] = time.perf_counter()

    state = planner_node(state)

    state["planning_end"] = time.perf_counter()

    state["planning_time"] = (
        state["planning_end"] - state["planning_start"]
    )

    return state

def build_graph():

    graph = StateGraph(AgentState)

    # ---------------- Nodes ---------------- #

    graph.add_node("planner", planner_wrapper)
    graph.add_node("executor", executor_node)
    graph.add_node("critic", critic_wrapper)
    graph.add_node("logger", logger_node)

    # ---------------- Entry ---------------- #

    graph.set_entry_point("planner")

    # ---------------- Edges ---------------- #

    graph.add_edge(
        "planner",
        "executor",
    )

    graph.add_conditional_edges(
        "executor",
        should_continue,
        {
            "continue": "executor",
            "critic": "critic",
        },
    )

    graph.add_edge(
        "critic",
        "logger",
    )

    

    graph.add_edge(
        "logger",
        END,
    )

    return graph.compile()