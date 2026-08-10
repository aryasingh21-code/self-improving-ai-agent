from loader import load_logs, load_memory

def main():

    logs = load_logs()
    memories = load_memory()

    print("=" * 70)
    print("SELF-IMPROVING AGENT DASHBOARD")
    print("=" * 70)

    print(f"\nFound {len(logs)} execution logs.\n")

    if not logs:
        return

    from metrics import compute_metrics

    metrics = compute_metrics(
        logs,
        memories,
    )

    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)

    print(f"Runs                : {metrics['runs']}")

    print(f"Success Rate        : {metrics['success_rate']:.1f}%")

    print(f"Average Score       : {metrics['average_score']:.2f}")

    print(f"Average Iterations  : {metrics['average_iterations']:.2f}")

    print(f"Average Tool Calls  : {metrics['average_tool_calls']:.2f}")

    print(f"Average Duration    : {metrics['average_duration']:.2f} sec")


    print()
    print("=" * 70)
    print("RECENT PERFORMANCE (Last 10 Runs)")
    print("=" * 70)

    print(
        f"{'Run':<6}"
        f"{'Score':<10}"
        f"{'Success':<10}"
        f"{'Iterations':<12}"
    )

    print("-" * 70)

    recent_logs = logs[-10:]

    start_run = len(logs) - len(recent_logs) + 1

    for i, log in enumerate(recent_logs, start=start_run):

        score = log.get("critic_score", "-")

        success = "✓" if log.get("success") else "✗"

        iterations = log.get("iterations", "-")

        print(
            f"{i:<6}"
            f"{str(score):<10}"
            f"{success:<10}"
            f"{str(iterations):<12}"
        )    


    print()
    print("=" * 70)
    print("LEARNING PROGRESS")
    print("=" * 70)

    total_runs = len(logs)

    window = min(10, max(1, total_runs // 2))

    first_runs = logs[:window]
    last_runs = logs[-window:]

    def avg_score(runs):
        if not runs:
            return 0
        return sum(
            r.get("critic_score", 0)
            for r in runs
        ) / len(runs)

    def success_rate(runs):
        if not runs:
            return 0
        return (
            sum(
                1
                for r in runs
                if r.get("success")
            )
            / len(runs)
            * 100
        )

    def avg_iterations(runs):
        if not runs:
            return 0
        return sum(
            r.get("iterations", 0)
            for r in runs
        ) / len(runs)

    def avg_duration(runs):
        if not runs:
            return 0
        return sum(
            r.get("duration_seconds", 0)
            for r in runs
        ) / len(runs)

    first_score = avg_score(first_runs)
    last_score = avg_score(last_runs)

    first_success = success_rate(first_runs)
    last_success = success_rate(last_runs)

    first_iterations = avg_iterations(first_runs)
    last_iterations = avg_iterations(last_runs)

    first_duration = avg_duration(first_runs)
    last_duration = avg_duration(last_runs)

    print(f"First {len(first_runs)} Runs")
    print("-" * 70)
    print(f"Success Rate : {first_success:.1f}%")
    print(f"Average Score: {first_score:.2f}")
    print(f"Iterations   : {first_iterations:.2f}")
    print(f"Duration     : {first_duration:.2f} sec")

    print()

    print(f"Last {len(last_runs)} Runs")
    print("-" * 70)
    print(f"Success Rate : {last_success:.1f}%")
    print(f"Average Score: {last_score:.2f}")
    print(f"Iterations   : {last_iterations:.2f}")
    print(f"Duration     : {last_duration:.2f} sec")

    print()

    print("Improvement")
    print("-" * 70)

    print(
        f"Score        : "
        f"{last_score - first_score:+.2f}"
    )

    print(
        f"Success Rate : "
        f"{last_success - first_success:+.1f}%"
    )

    print(
        f"Iterations   : "
        f"{last_iterations - first_iterations:+.2f}"
    )

    print(
        f"Duration     : "
        f"{last_duration - first_duration:+.2f} sec"
    )

    print()
    print("=" * 70)
    print("MEMORY")
    print("=" * 70)

    print(
        f"Stored Strategies      : "
        f"{metrics['stored_strategies']}"
    )

    print(
        f"Successful Strategies  : "
        f"{metrics['successful_strategies']}"
    )

    print(
        f"Failed Strategies      : "
        f"{metrics['failed_strategies']}"
    )

    print(
        f"Average Success Weight : "
        f"{metrics['average_success_weight']:.2f}"
    )

    print()

    most_used = metrics["most_used_strategy"]

    if most_used:

        print("Most Used Strategy")
        print("-" * 70)

        print(
            f"Task        : "
            f"{most_used.get('task','')}"
        )

        print(
            f"Usage Count : "
            f"{most_used.get('usage_count',0)}"
        )

        print()

    best = metrics["highest_scoring_strategy"]

    if best:

        print("Highest Scoring Strategy")
        print("-" * 70)

        print(
            f"Task   : "
            f"{best.get('task','')}"
        )

        print(
            f"Score  : "
            f"{best.get('critic_score',0)}"
        )

        print(
            f"Weight : "
            f"{best.get('success_weight',1.0):.2f}"
        )


if __name__ == "__main__":
    main()