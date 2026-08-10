import json
from datetime import datetime
from rich.console import Console
from rich.table import Table

import matplotlib.pyplot as plt
import pandas as pd

from config import MAX_ITERATIONS
from main import run

from pathlib import Path


import shutil
import stat
import time
from pathlib import Path

import os
import stat


def remove_readonly(func, path, exc_info):
    """
    Handle read-only files on Windows.
    """
    Path(path).chmod(stat.S_IWRITE)
    func(path)


def reset_repo(repo_path: str):

    repo = Path(repo_path)

    clean_repo = Path(f"{repo_path}_clean")

    if not clean_repo.exists():
        raise FileNotFoundError(
            f"Missing clean repo: {clean_repo}"
        )

    if not clean_repo.exists():
        raise FileNotFoundError(clean_repo)

    if not any(clean_repo.iterdir()):
        raise RuntimeError(
            f"{clean_repo} is empty. Refusing to overwrite {repo}."
        )

    if repo.exists():
        shutil.rmtree(repo, onerror=remove_readonly)

    shutil.copytree(clean_repo, repo)


def discover_repositories():
    """
    Discover every benchmark repository that has a matching *_clean copy.
    """

    eval_dir = Path("eval")

    repos = []

    for path in sorted(eval_dir.iterdir()):

        if (
            path.is_dir()
            and not path.name.endswith("_clean")
            and (eval_dir / f"{path.name}_clean").exists()
        ):
            repos.append(path)

    return repos






console = Console()
BENCHMARK_HISTORY = Path("benchmark_results.json")

def save_benchmark_history(results):
    """
    Append one benchmark run to benchmark_results.json.
    """

    if BENCHMARK_HISTORY.exists():
        try:
            with open(BENCHMARK_HISTORY, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []
    else:
        history = []

    average_score = (
        sum(s.get("critic_score", 0) for s in results)
        / len(results)
    )

    success_rate = (
        sum(s["test_passed"] for s in results)
        / len(results)
        * 100
    )

    average_time = (
        sum(s["duration_seconds"] for s in results)
        / len(results)
    )

    average_iterations = (
        sum(s["iteration"] for s in results)
        / len(results)
    )

    average_tool_calls = (
        sum(s["tool_calls"] for s in results)
        / len(results)
    )

    memory_retrieval_rate = (
        sum(bool(s.get("retrieved_memories")) for s in results)
        / len(results)
        * 100
    )

    memory_reuse_rate = (
        sum(bool(s.get("memory_reused", False)) for s in results)
        / len(results)
        * 100
    )



    history.append(
        {
            "timestamp": datetime.now().isoformat(),

            "average_score": round(average_score, 2),
            "success_rate": round(success_rate, 2),
            "average_time": round(average_time, 2),
            "average_iterations": round(average_iterations, 2),
            "average_tool_calls": round(average_tool_calls, 2),
            "memory_retrieval_rate": round(memory_retrieval_rate, 2),
            "memory_reuse_rate": round(memory_reuse_rate, 2),

            "repositories": [
                {
                    "repo": Path(s["repo_path"]).name,
                    "task": s["task"],
                    "critic_score": s.get("critic_score", 0),
                    "success": s["test_passed"],
                    "iterations": s["iteration"],
                    "time": round(s["duration_seconds"], 2),
                }
                for s in results
            ],
        }
    )

    with open(BENCHMARK_HISTORY, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=4)

    print(
        f"\n[Benchmark] History saved to {BENCHMARK_HISTORY}"
    )

def generate_dashboard():

    if not BENCHMARK_HISTORY.exists():
        return

    with open(BENCHMARK_HISTORY, "r", encoding="utf-8") as f:
        history = json.load(f)

    if not history:
        return

    df = pd.DataFrame(history)

    dashboard_dir = Path("benchmark_dashboard")
    dashboard_dir.mkdir(exist_ok=True)

    metrics = [
        ("success_rate", "Success Rate (%)"),
        ("average_time", "Average Runtime (s)"),
        ("average_score", "Average Score"),
        ("average_iterations", "Average Iterations"),
        ("average_tool_calls", "Average Tool Calls"),
        ("memory_retrieval_rate", "Memory Retrieval Rate (%)"),
        ("memory_reuse_rate", "Memory Reuse Rate (%)"),
    ]

    for column, title in metrics:

        if column not in df.columns:
            continue

        plt.figure(figsize=(8,4))
        plt.plot(df[column], marker="o")
        plt.title(title)
        plt.xlabel("Benchmark Run")
        plt.ylabel(title)
        plt.grid(True)

        plt.tight_layout()
        plt.savefig(
            dashboard_dir /
            f"{column}.png"
        )
        plt.close()

    fig, axes = plt.subplots(3,3, figsize=(14,10))

    axes = axes.flatten()

    for ax, (column, title) in zip(axes, metrics):

        if column not in df.columns:
            continue

        ax.plot(df[column], marker="o")
        ax.set_title(title)
        ax.grid(True)

    for ax in axes[len(metrics):]:
        ax.axis("off")

    plt.tight_layout()

    plt.savefig(
        dashboard_dir / "dashboard.png"
    )

    plt.close()

    print(
        f"\nDashboard saved to {dashboard_dir}"
    )

with open("benchmark_tasks.json", "r", encoding="utf-8") as f:
    task_map = {
        task["repo"]: task
        for task in json.load(f)
    }

results = []
memory_records = []

repositories = discover_repositories()

for repo in repositories:

    repo_key = str(repo).replace("\\", "/")

    if repo_key not in task_map:
        console.print(
            f"[yellow]Skipping {repo_key} (no task defined)[/yellow]"
        )
        continue

    benchmark = task_map[repo_key]

    reset_repo(repo_key)

    console.rule(
        f"[bold blue]{benchmark['task']}[/bold blue]"
    )

    state = run(
        benchmark["task"],
        repo_key,
        MAX_ITERATIONS,
        verbose=False,
    )

    results.append(state)

    selected_strategy = state.get("selected_strategy") or {}

    retrieved = bool(state.get("memory_retrieved"))
    used = bool(state.get("memory_reused"))
    passed = bool(state.get("test_passed"))

    baseline_iterations = selected_strategy.get("avg_iterations")

    iterations_saved = None
    if used and baseline_iterations is not None:
        iterations_saved = round(
            baseline_iterations - state["iteration"], 2
        )

    helpful = used and passed

    memory_records.append(
        {
            "retrieved": retrieved,
            "strategy_name": selected_strategy.get("strategy_name"),
            "used": used,
            "test_passed": passed,
            "iterations_saved": iterations_saved,
            "helpful": helpful,
        }
    )

    console.print(
        f"[bold]Retrieved:[/bold] "
        f"{selected_strategy.get('strategy_name', '(none)')}"
    )
    console.print(f"[bold]Used:[/bold] {'Yes' if used else 'No'}")
    console.print(
        f"[bold]Tests Passed:[/bold] {'Yes' if passed else 'No'}"
    )
    console.print(
        f"[bold]Iterations Saved:[/bold] "
        f"{iterations_saved if iterations_saved is not None else 'N/A'}"
    )

console.rule("[bold green]BENCHMARK SUMMARY[/bold green]")

table = Table()
table.add_column("Repository")
table.add_column("Task")
table.add_column("Score")
table.add_column("Success")
table.add_column("Iterations")
table.add_column("Time")

for state in results:

    table.add_row(
        Path(state["repo_path"]).name,
        state["task"],
        f"{state.get('critic_score',0):.1f}",
        "✓" if state["test_passed"] else "✗",
        str(state["iteration"]),
        f"{state['duration_seconds']:.2f}s",
    )

console.print(table)

average_score = (
    sum(s.get("critic_score",0) for s in results)
    / len(results)
)

success_rate = (
    sum(s["test_passed"] for s in results)
    / len(results)
    *100
)

average_time = (
    sum(s["duration_seconds"] for s in results)
    / len(results)
)

average_iterations = (
    sum(s["iteration"] for s in results)
    / len(results)
)

average_tool_calls = (
    sum(s["tool_calls"] for s in results)
    / len(results)
)

memory_retrieval_rate = (
    sum(
        s.get("memory_retrieved", False)
        for s in results
    )
    / len(results)
    * 100
)

memory_reuse_rate = (
    sum(
        bool(s.get("memory_reused", False))
        for s in results
    )
    / len(results)
    * 100
)

passed = sum(1 for s in results if s["test_passed"])
failed = len(results) - passed

console.print()

console.print(
    f"[bold]Average Score:[/bold] {average_score:.2f}"
)

console.print(
    f"[bold]Success Rate:[/bold] {success_rate:.1f}%"
)

console.print(
    f"[bold]Average Time:[/bold] {average_time:.2f}s"
)

console.print(
    f"[bold]Average Iterations:[/bold] {average_iterations:.2f}"
)

console.print(
    f"[bold]Average Tool Calls:[/bold] {average_tool_calls:.2f}"
)

console.print(
    f"[bold]Memory Retrieval Rate:[/bold] {memory_retrieval_rate:.1f}%"
)

console.print(
    f"[bold]Memory Reuse Rate:[/bold] {memory_reuse_rate:.1f}%"
)

console.print(
    f"[bold]Passed:[/bold] {passed}/{len(results)}"
)

console.print(
    f"[bold]Failed:[/bold] {failed}/{len(results)}"
)

retrieved_count = sum(1 for r in memory_records if r["retrieved"])
used_count = sum(1 for r in memory_records if r["used"])
helpful_count = sum(1 for r in memory_records if r["helpful"])

helpfulness = (
    helpful_count / used_count * 100
    if used_count > 0
    else 0.0
)

console.print()
console.print("[bold]Memory Effectiveness[/bold]")
console.print(f"Memory retrieved: {retrieved_count} runs")
console.print(f"Actually used: {used_count}")
console.print(f"Helpful: {helpful_count}")
console.print(f"Helpfulness = {helpfulness:.0f}%")

save_benchmark_history(results)
generate_dashboard()