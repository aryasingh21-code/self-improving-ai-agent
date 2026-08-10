from statistics import mean


def compute_metrics(logs, memories=None):
    """
    Compute aggregate statistics over execution logs.
    """

    total_runs = len(logs)

    successful = [
        log
        for log in logs
        if log.get("success") is True
    ]

    scores = [
        log["critic_score"]
        for log in logs
        if isinstance(log.get("critic_score"), (int, float))
    ]

    iterations = [
        log["iterations"]
        for log in logs
        if isinstance(log.get("iterations"), int)
    ]

    tool_calls = [
        log["tool_calls"]
        for log in logs
        if isinstance(log.get("tool_calls"), int)
    ]

    durations = [
        log["duration_seconds"]
        for log in logs
        if isinstance(log.get("duration_seconds"), (int, float))
        and log["duration_seconds"] > 0
    ]


    if memories is None:
        memories = []

    stored_strategies = len(memories)

    successful_strategies = sum(
        1
        for memory in memories
        if memory.get("times_succeeded", 0) > 0
    )

    failed_strategies = sum(
        1
        for memory in memories
        if memory.get("times_failed", 0) > 0
    )

    success_weights = [
        memory.get("success_weight", 1.0)
        for memory in memories
    ]

    average_success_weight = (
        mean(success_weights)
        if success_weights
        else 0
    )

    most_used_strategy = None

    if memories:
        most_used_strategy = max(
            memories,
            key=lambda m: m.get("usage_count", 0),
        )

    highest_scoring_strategy = None

    if memories:
        highest_scoring_strategy = max(
            memories,
            key=lambda m: m.get("critic_score", 0),
        )



    return {

        "runs": total_runs,

        "success_rate": (
            len(successful) / total_runs * 100
            if total_runs
            else 0
        ),

        "average_score": (
            mean(scores)
            if scores
            else 0
        ),

        "average_iterations": (
            mean(iterations)
            if iterations
            else 0
        ),

        "average_tool_calls": (
            mean(tool_calls)
            if tool_calls
            else 0
        ),

        "average_duration": (
            mean(durations)
            if durations
            else 0
        ),

        "stored_strategies": stored_strategies,

        "successful_strategies": successful_strategies,

        "failed_strategies": failed_strategies,

        "average_success_weight": average_success_weight,

        "most_used_strategy": most_used_strategy,

        "highest_scoring_strategy": highest_scoring_strategy,
    }