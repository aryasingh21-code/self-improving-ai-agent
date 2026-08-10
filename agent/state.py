from typing import Any, Dict, List, TypedDict


class ActionRecord(TypedDict):
    thought: str
    action: str
    action_input: Dict[str, Any]
    observation: str


class AgentState(TypedDict):
    # ======================================================
    # Task Information
    # ======================================================

    task: str
    repo_path: str
    repo_listing: str

    # ======================================================
    # Planner
    # ======================================================

    plan: str

    selected_strategy: Dict[str, Any]

        # Planner grounding
    planner_reasoning: str
    planner_evidence: List[str]
    planner_next_action: str

    planner_confidence: float
    memory_context: str

    # Memory
    retrieved_memories: List[Dict[str, Any]]
    memory_retrieved: bool
    memory_reused: bool

    planner_used_memory: bool

    strategy_reasoning: str

    strategy_context: str
    selected_strategy_name: str

    # ======================================================
    # Execution History
    # ======================================================

    history: List[ActionRecord]

    # ======================================================
    # Loop Control
    # ======================================================

    iteration: int
    max_iterations: int
    finished: bool

    # Prevent infinite loops by remembering recent actions
    action_history: List[Dict[str, Any]]
    repeat_count: int

    # ======================================================
    # Test Status
    # ======================================================
    root_cause: str
    fix_applied: str
    tool_sequence: List[str]
    loop_detected: bool
    search_history: List[Dict[str,Any]]
    test_passed: bool
    test_output: str
    tests_run: int
    code_changed_since_tests: bool

    # ======================================================
    # Final Result
    # ======================================================

    final_summary: str

    # ======================================================
    # Repository Context
    # ======================================================

    files_read: List[str]
    files_modified: List[str]

    # ======================================================
    # Tool Usage
    # ======================================================

    tools_used: List[str]
    tool_calls: int

    # ======================================================
    # Last Tool Execution
    # ======================================================

    last_action: str
    last_observation: str

    # Used for detecting repeated identical tool calls
    last_action_signature: str

    # ======================================================
    # Git Information
    # ======================================================

    git_status: str
    git_diff: str
    git_diff_stat: str

    # ======================================================
    # Execution Metrics
    # ======================================================

    start_time: float
    end_time: float
    duration_seconds: float

    # ======================================================
    # Summary Statistics
    # ======================================================

    stats: Dict[str, Any]


    critic_report: Dict[str, Any]
    improvement_notes: str
    next_action_hint: str

    planner_token_usage: Dict[str, int]
    executor_token_usage: Dict[str, int]
    critic_token_usage: Dict[str, int]

    log_filename: str
    log_path: str

    critic_score: float
    critic_feedback: str


    planning_time: float
    execution_time: float
    critic_time: float

    planning_start: float
    planning_end: float

    execution_start: float
    execution_end: float

    critic_start: float
    critic_end: float


    adopted_strategy_id: str | None