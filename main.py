import argparse
import time

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table
from rich.text import Text
from agent.graph import build_graph
from agent.state import AgentState
from config import MAX_ITERATIONS, REPO_PATH

from tools.list_files import list_files


console = Console()


def run(
    task: str,
    repo_path: str,
    max_iterations: int,
    verbose: bool = True,
):
    app = build_graph()

    repo_listing = list_files(repo_path)

    start_time = time.perf_counter()

    initial_state: AgentState = {
        # ======================================================
        # Task
        # ======================================================

        "task": task,
        "repo_path": repo_path,
        "repo_listing": repo_listing,

        # ======================================================
        # Planner
        # ======================================================

        "plan": "",
        "memory_context": "",
        "retrieved_memories": [],
        "memory_retrieved": False,
        "memory_reused": False,

        # ======================================================
        # History
        # ======================================================

        "history": [],

        "code_changed_since_tests": False,

        # ======================================================
        # Loop Control
        # ======================================================

        "iteration": 0,
        "max_iterations": max_iterations,
        "finished": False,

        "action_history": [],
        "repeat_count": 0,

        # ======================================================
        # Tests
        # ======================================================

        "test_passed": False,
        "test_output": "",
        "tests_run": 0,

        # ======================================================
        # Final Summary
        # ======================================================

        "final_summary": "",

        # ======================================================
        # Repository Context
        # ======================================================

        "files_read": [],
        "files_modified": [],

        # ======================================================
        # Tool Tracking
        # ======================================================

        "tools_used": [],
        "tool_sequence": [],
        "tool_calls": 0,

        # ======================================================
        # Last Action
        # ======================================================

        "last_action": "",
        "last_observation": "",
        "last_action_signature": "",

        # ======================================================
        # Git
        # ======================================================

        "git_status": "",
        "git_diff": "",
        "git_diff_stat": "",

        # ======================================================
        # Timing
        # ======================================================

        "start_time": start_time,
        "end_time": 0.0,
        "duration_seconds": 0.0,

        # ======================================================
        # Statistics
        # ======================================================

        "stats": {},

        # ======================================================
        # Token Usage
        # ======================================================

        "planner_token_usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
        "executor_token_usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },
        "critic_token_usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
        },

        "critic_score": 0.0,
        "critic_feedback": "",



        "planning_time": 0.0,
        "execution_time": 0.0,
        "critic_time": 0.0,

        "planning_start": 0.0,
        "planning_end": 0.0,

        "execution_start": 0.0,
        "execution_end": 0.0,

        "critic_start": 0.0,
        "critic_end": 0.0,


        "adopted_strategy_id": None,


    }
    if verbose:
        console.print(
            Panel(
                f"[bold]Task:[/bold] {task}\n"
                f"[bold]Repo:[/bold] {repo_path}",
                title="Self-Improving Agent",
            )
        )

    final_state = app.invoke(initial_state)


    if verbose:
        console.print(
            Panel(
                Markdown(final_state["plan"] or "(no plan produced)"),
                title="Plan",
            )
        )

    for i, rec in enumerate(final_state["history"], start=1):
        if verbose:
            console.print(
                Panel(
                    f"[bold]Thought:[/bold] {rec['thought']}\n"
                    f"[bold]Action:[/bold] {rec['action']}({rec['action_input']})\n\n"
                    f"[bold]Observation:[/bold]\n{rec['observation']}",
                    title=f"Step {i}",
                )
            )
    if verbose:
        console.print(
            Panel(
                final_state["final_summary"]
                or "(agent hit maximum iterations without finishing)",
                title="Final Summary",
                style="green" if final_state["test_passed"] else "yellow",
            )
        )

        console.print(
            Panel(
                Text(final_state["test_output"] or "(tests not run)"),
                title="Last Test Output",
            )
        )

    # ======================================================
    # Execution Summary
    # ======================================================

    status = (
        "[bold green]SUCCESS ✅[/bold green]"
        if final_state["test_passed"]
        else "[bold red]FAILED ❌[/bold red]"
    )

    summary = Table(show_header=False, box=None)

    summary.add_row("Task", final_state["task"])
    summary.add_row("Status", status)
    summary.add_row("Iterations", str(final_state["iteration"]))
    summary.add_row("Tool Calls", str(final_state["tool_calls"]))
    summary.add_row("Tests Run", str(final_state["tests_run"]))

    summary.add_row(
        "Planning Time",
        f"{final_state.get('planning_time', 0):.2f} sec",
    )

    summary.add_row(
        "Execution Time (Agent)",
        f"{final_state.get('execution_time', 0):.2f} sec",
    )

    summary.add_row(
        "Critic Time",
        f"{final_state.get('critic_time', 0):.2f} sec",
    )

    summary.add_row(
        "Total Time",
        f"{final_state['duration_seconds']:.2f} sec",
    )

    if final_state.get("critic_score") is not None:
        summary.add_row(
            "Critic Score",
            f"{float(final_state['critic_score']):.1f}/10",
        )
    if verbose:
        console.print(
            Panel(
                summary,
                title="Execution Summary",
                border_style="green",
            )
        )

    # ======================================================
    # Tools Used
    # ======================================================

    tools_used = sorted(set(final_state["tools_used"]))
    if verbose:
        console.print(
            Panel(
                "\n".join(f"✓ {tool}" for tool in tools_used) or "(none)",
                title="Tools Used",
            )
        )
    # ======================================================
    # Files Read
    # ======================================================
    files_read = sorted(set(final_state["files_read"]))
    files_modified = sorted(set(final_state["files_modified"]))
    if verbose:
        console.print(
            Panel(
                "\n".join(files_read) or "(none)",
                title="Files Read",
            )
        )

    # ======================================================
    # Files Modified
    # ======================================================
    if verbose:
        console.print(
            Panel(
                "\n".join(files_modified) or "(none)",
                title="Files Modified",
            )
        )


    # ======================================================
    # Git Summary
    # ======================================================

    if (
        final_state["git_diff_stat"]
        and "Repository is not under Git." not in final_state["git_status"]
    ):
        if verbose:
            console.print(
            Panel(
                final_state["git_diff_stat"],
                title="Git Diff Summary",
            )
        )

    # ======================================================
    # Git Status
    # ======================================================

    if (
        final_state["git_status"]
        and "Repository is not under Git." not in final_state["git_status"]
    ):
        if verbose:
            console.print(
                Panel(
                    Text(final_state["git_status"]),
                    title="Git Status",
                )
            )

    # ======================================================
    # Critic Feedback (Phase 2 Foundation)
    # ======================================================

    if final_state.get("critic_feedback"):

        critic_text = (
            f"[bold]Score:[/bold] "
            f"{float(final_state.get('critic_score', 0)):.1f}/10\n\n"
            f"{final_state['critic_feedback']}"
        )
        if verbose:

            console.print(
                Panel(
                    critic_text,
                    title="Critic Report",
                    border_style="magenta",
                )
            )
    # ======================================================
    # Git Diff (Optional)
    # ======================================================

    if final_state["git_diff"]:
        if verbose:
            console.print(
                Panel(
                    Text(final_state["git_diff"][:5000]),
                    title="Git Diff",
                )
            )

    if verbose:
        console.rule()
    
        console.print("[bold green]Execution completed successfully.[/bold green]")

        console.rule()

    return final_state

    
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Self-Improving Coding Agent (Phase 1)"
    )

    parser.add_argument(
        "task",
        type=str,
        help="Natural language task",
    )

    parser.add_argument(
        "--repo",
        type=str,
        default=REPO_PATH,
        help="Repository path",
    )

    parser.add_argument(
        "--max-iterations",
        type=int,
        default=MAX_ITERATIONS,
    )

    args = parser.parse_args()

    run(
        args.task,
        args.repo,
        args.max_iterations,
    )