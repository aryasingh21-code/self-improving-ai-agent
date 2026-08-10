import json
import re
import time
import os
from langchain_ollama import ChatOllama

from config import OLLAMA_MODEL, OLLAMA_BASE_URL
from agent.prompts import TOOL_DESCRIPTIONS, EXECUTOR_TURN_TEMPLATE
from agent.state import AgentState
from difflib import get_close_matches
from tools.list_files import list_files
from tools.read_file import read_file
from tools.write_file import write_file
from tools.search_code import search_code
from tools.run_tests import run_tests
from tools.shell_tool import shell_tool




import subprocess


def _is_git_repo(repo_path: str) -> bool:
    result = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


LLM = ChatOllama(
    model=OLLAMA_MODEL,
    base_url=OLLAMA_BASE_URL,
    temperature=0.1,
    num_ctx=8192,
)

TOOLS = {
    "list_files": list_files,
    "search_code": search_code,
    "read_file": read_file,
    "write_file": write_file,
    "run_tests": run_tests,
    "shell": shell_tool,
}


def remember(state, key, value, unique=True):
    state.setdefault(key, [])

    if unique:
        if value not in state[key]:
            state[key].append(value)
    else:
        state[key].append(value)


def _format_history(history, max_steps=8):
    """
    Send only the most recent execution steps to the LLM.
    """

    if not history:
        return "(none)"

    history = history[-max_steps:]

    out = []

    for i, h in enumerate(history, start=1):
        out.append(
            f"[{i}] "
            f"{h['action']} "
            f"{h['action_input']}\n"
            f"{h['observation'][:1200]}"
        )

    return "\n\n".join(out)


def _extract_json(text: str):
    """
    Extract the first JSON object produced by the LLM.
    """

    text = text.strip()

    text = re.sub(
        r"^```(?:json)?|```$",
        "",
        text,
        flags=re.MULTILINE,
    ).strip()

    match = re.search(r"\{.*\}", text, re.DOTALL)

    if not match:
        raise ValueError("No JSON object found.")

    return json.loads(match.group())

MAX_JSON_RETRIES = 3

def _invoke_json(prompt: str):
    """
    Invoke the LLM and automatically retry if invalid JSON is returned.
    Also returns token usage when available.
    """

    last_error = None

    for attempt in range(MAX_JSON_RETRIES):

        response = LLM.invoke(prompt)

        raw = response.content

        usage = getattr(response, "usage_metadata", {}) or {}

        try:
            parsed = _extract_json(raw)

            return parsed, raw, usage

        except Exception as e:
            last_error = e

            prompt += (
                "\n\nYour previous response was not valid JSON."
                "\nReturn ONLY a valid JSON object."
            )

    raise ValueError(last_error)


def _signature(action: str, action_input: dict):
    """
    Unique identifier for one tool invocation.

    Used for loop detection.
    """

    return json.dumps(
        {
            "action": action,
            "input": action_input,
        },
        sort_keys=True,
    )


def _update_git_info(state: AgentState):
    """
    Automatically capture repository status after edits.
    """

    if _is_git_repo(state["repo_path"]):
        state["git_status"] = shell_tool(
            repo_path=state["repo_path"],
            command="git status --short",
        )

        state["git_diff"] = shell_tool(
            repo_path=state["repo_path"],
            command="git diff",
        )

        state["git_diff_stat"] = shell_tool(
            repo_path=state["repo_path"],
            command="git diff --stat",
        )
    else:
        state["git_status"] = "Repository is not under Git."
        state["git_diff"] = ""
        state["git_diff_stat"] = ""

  
def _update_stats(state: AgentState):
    """
    Populate execution statistics.
    """

    state["stats"] = {

        "iterations": state["iteration"],
        "tool_calls": state["tool_calls"],
        "tests_run": state["tests_run"],
        "files_read": len(state["files_read"]),
        "files_modified": len(state["files_modified"]),
        "success": state["test_passed"],
        "planning_time": round(state.get("planning_time", 0), 2),
        "execution_time": round(state.get("execution_time", 0), 2),
        "critic_time": round(state.get("critic_time", 0), 2),
        "total_time": round(
            state.get("planning_time", 0)
            + state.get("execution_time", 0)
            + state.get("critic_time", 0),
            2,
        ),

        "planner_tokens": state.get(
            "planner_token_usage",
            {},
        ),

        "executor_tokens": state.get(
            "executor_token_usage",
            {},
        ),

        "critic_tokens": state.get(
            "critic_token_usage",
            {},
        ),

    }

def _avoid_stuck_reads(state: AgentState, action: str, action_input: dict):
    """
    Prevent the executor from repeatedly reading the same file.

    Strategy:
    1. If implementation already read, read the failing test.
    2. If both are already read, search for the symbol.
    3. If that search was already tried, escalate to run_tests.
    """

    if action != "read_file":
        return action, action_input

    path = action_input.get("path", "")

    if not path:
        return action, action_input

    files_read = state.get("files_read", [])

    # first read is always allowed
    if path not in files_read:
        return action, action_input

    repo_files = state.get("repo_listing", "").splitlines()

    # -----------------------------------------
    # Read failing test before rereading source
    # -----------------------------------------

    test_files = [
        f
        for f in repo_files
        if (
            f.startswith("test_")
            or "/test_" in f
            or "/tests/" in f
            or f.startswith("tests/")
        )
    ]

    unread_tests = [
        f
        for f in test_files
        if f not in files_read
    ]

    if unread_tests:
        return "read_file", {
            "path": unread_tests[0]
        }

    # -----------------------------------------
    # Otherwise search for the symbol
    # -----------------------------------------

    symbol = path.split("/")[-1].split(".")[0]

    search_input = {"query": symbol}

    # Already tried this exact search — don't repeat it, escalate instead.
    if search_input in state.get("search_history", []):
        return "run_tests", {}

    return "search_code", search_input


def _avoid_stuck_search(state: AgentState, action: str, action_input: dict):
    """
    Escalate instead of repeating an identical search_code query.
    """

    if action != "search_code":
        return action, action_input

    sig = _signature("search_code", action_input)
    seen_signatures = [
        h["signature"] for h in state.get("action_history", [])
    ]

    if sig in seen_signatures:
        return "run_tests", {}

    return action, action_input

LEGAL_NEXT_ACTIONS = {
    "successful_write": {"run_tests"},
    "run_tests": {
        "read_file",
        "write_file",
        "finish",
    },
}

def _enforce_legal_transition(state, action, action_input):
    """
    Hard guard: illegal transitions get forced, not silently swapped.

    Only gates on a SUCCESSFUL write. A failed write should not force
    run_tests -- nothing changed, so the model should be free to
    re-read, search, or try a different patch.
    """

    last = state.get("last_action", "")
    allowed = LEGAL_NEXT_ACTIONS.get(last)

    if not allowed or action in allowed or action == "finish":
        return action, action_input, None

    note = f"Blocked illegal transition '{action}' after '{last}'. Forcing 'run_tests'."
    return "run_tests", {}, note


def _describe_loop(state, action, action_input):
    """
    Build a specific, actionable message instead of a generic
    'loop detected' warning -- names the file/action being repeated
    and suggests concrete alternatives.
    """

    repo_files = state.get("repo_listing", "").splitlines()

    if action == "read_file":
        path = action_input.get("path", "the file")

        # Try to point at a plausible test file for this source file.
        stem = path.split("/")[-1].split(".")[0]
        candidates = [
            f for f in repo_files
            if f"test_{stem}" in f or f"tests/{stem}" in f
        ]
        suggestion = (
            f"Inspect {candidates[0]}"
            if candidates
            else "Search for the failing symbol with search_code"
        )

        return (
            f"Already inspected {path}. Reading it again is unlikely "
            f"to reveal anything new.\n"
            f"Instead:\n"
            f"- Run tests to check the current state\n"
            f"- {suggestion}"
        )

    if action == "search_code":
        query = action_input.get("query", "that term")
        return (
            f"Already searched for '{query}' with the same result.\n"
            f"Instead:\n"
            f"- Run tests to see the current failure\n"
            f"- Read the source file directly instead of searching again"
        )

    if action == "run_tests":
        return (
            "Already re-ran the tests without changing any code in between.\n"
            "Instead:\n"
            "- Identify the exact line responsible for the failure\n"
            "- Call write_file with a targeted fix, then run_tests once"
        )

    if action == "write_file":
        path = action_input.get("path", "the file")
        return (
            f"The same edit to {path} was already attempted and didn't fix "
            f"the tests.\n"
            f"Instead:\n"
            f"- Re-read the test file to check the exact expected behavior\n"
            f"- Try a different, more targeted change"
        )

    return (
        f"Repeating '{action}' is not making progress.\n"
        f"Choose a different tool or strategy."
    )

def _force_write_fix(state):
    """
    Focused follow-up call used only when the model is stuck looping
    instead of applying the fix it already diagnosed. Forces a
    write_file action on the source file (never the test file),
    using the existing history as evidence.
    """

    history_text = _format_history(state["history"], max_steps=6)

    files_read = state.get("files_read", [])

    def _is_test_file(p):
        name = p.split("/")[-1]
        return (
            name.startswith("test_")
            or p.startswith("tests/")
            or "/tests/" in p
        )

    source_candidates = [f for f in files_read if not _is_test_file(f)]
    test_candidates = [f for f in files_read if _is_test_file(f)]

    source_hint = (
        f"The implementation file you must edit is: {source_candidates[-1]}"
        if source_candidates
        else "Identify the implementation file (NOT the test file) from the history below."
    )

    forbidden = (
        f"Do NOT edit {test_candidates[0]} or any other test file — "
        f"it is the test, not the bug."
        if test_candidates
        else "Do NOT edit any file starting with 'test_' or under 'tests/'."
    )

    prompt = (
        "You already have enough evidence to fix this bug (see history "
        "below) but keep repeating an action that changes nothing.\n\n"
        f"History:\n{history_text}\n\n"
        f"{source_hint}\n"
        f"{forbidden}\n\n"
        "Respond with ONLY this JSON shape, nothing else:\n"
        '{"thought": "...", "action": "write_file", '
        '"action_input": {"path": "...", "old_str": "...", "new_str": "..."}}\n'
        "old_str must be the EXACT broken line copied from the history above. "
        "new_str must be different from old_str and must be the corrected line."
    )

    try:
        parsed, _, usage = _invoke_json(prompt)
        return (
            parsed.get("action", ""),
            parsed.get("action_input", {}) or {},
            parsed.get("thought", ""),
            usage,
        )
    except Exception:
        return None, None, None, {}

def executor_node(state: AgentState) -> AgentState:
    print(">>> EXECUTOR VERSION: search-loop-fix-v2 <<<")
    # ---------------------------------------------------------
    # Start execution timer (only once)
    # ---------------------------------------------------------
    if state["execution_start"] == 0:
        state["execution_start"] = time.perf_counter()

    state.setdefault("root_cause", "")
    state.setdefault("fix_applied", "")
    state.setdefault("tool_sequence", [])
    state.setdefault("loop_detected", False)
    state.setdefault(
        "executor_token_usage",
        {
            "prompt_tokens":0,
            "completion_tokens":0,
            "total_tokens":0
        }
    )
    tool_time = 0.0

    prompt = TOOL_DESCRIPTIONS + "\n" + EXECUTOR_TURN_TEMPLATE.format(
        task=state["task"],
        repo_path=state["repo_path"],
        repo_listing="(repository listing omitted after planning)",

        memory_context=state.get("memory_context", ""),

        plan=state["plan"],

        relevant_files="\n".join(
            state.get("planner_relevant_files", [])
        ) or "(none)",

        planner_evidence="\n".join(
            state.get("planner_evidence", [])
        ) or "(none)",


        planner_reasoning=(
            state["planner_reasoning"]
            if state.get("planner_confidence",0) >= 0.9
            else "Planner is uncertain. Verify with tool outputs."
        ),

        planner_confidence=state.get(
            "planner_confidence",
            0.0,
        ),

        planner_next_action=(
            state["planner_next_action"]
            if state.get("planner_confidence",0) >= 0.9
            else "run_tests"
        ),

        last_action=state.get("last_action", "(none)"),
        last_observation=state.get("last_observation", "(none)"),
        next_action_hint=state.get("next_action_hint", "(none)"),

        history=_format_history(state["history"]),
        files_read="\n".join(state["files_read"]) or "(none)",
        files_modified="\n".join(state["files_modified"]) or "(none)",
        tools_used="\n".join(state["tools_used"]) or "(none)",

        iteration=state["iteration"] + 1,
        max_iterations=state["max_iterations"],
    )


    raw = ""
    try:
        parsed, raw, usage = _invoke_json(prompt)

        thought = parsed.get("thought", "")

        action = parsed.get("action", "")

        action_input = parsed.get("action_input", {}) or {}

        if (
            state.get("selected_strategy")
            and state.get("planner_confidence",0) >= 0.9
        ):

            thought = (
                "[Planner reused previous strategy]\n\n"
                + thought
            )

        # ---------------------------------------------------------
        # State-machine overrides
        # ---------------------------------------------------------

        loop_break_applied = False

        action, action_input, transition_note = _enforce_legal_transition(
            state, action, action_input
        )

        if transition_note:
            thought = f"[{transition_note}]\n\n{thought}"

        # Previous iteration detected a loop.
        elif state.get("loop_detected"):

            print(
                f"[LOOP OVERRIDE] Entered loop-break branch. "
                f"Proposed action was: {action}"
            )

            state["loop_detected"] = False

            is_unproductive = (
                (
                    action == "read_file"
                    and action_input.get("path") in state.get("files_read", [])
                )
                or (
                    action == "run_tests"
                    and not state.get("code_changed_since_tests")
                    and state.get("tests_run", 0) > 0
                )
                or (
                    action == "search_code"
                    and _signature("search_code", action_input)
                    in [h["signature"] for h in state.get("action_history", [])]
                )
            )

            if is_unproductive:

                def _is_test_path(p):
                    name = p.split("/")[-1]
                    return (
                        name.startswith("test_")
                        or p.startswith("tests/")
                        or "/tests/" in p
                    )

                def _valid_forced_write(a, inp):
                    if a != "write_file" or not inp:
                        return False
                    path = inp.get("path")
                    if not path:
                        return False
                    if _is_test_path(path):
                        return False
                    if "content" in inp:
                        return True
                    old = inp.get("old_str", "")
                    new = inp.get("new_str", "")
                    if not old or not new:
                        return False
                    if old.strip() == new.strip():
                        return False
                    return True

                forced_action = forced_input = forced_thought = None
                forced_usage = {}

                for _attempt in range(2):
                    forced_action, forced_input, forced_thought, forced_usage = (
                        _force_write_fix(state)
                    )
                    if _valid_forced_write(forced_action, forced_input):
                        break

                if _valid_forced_write(forced_action, forced_input):
                    action, action_input = forced_action, forced_input
                    thought = (
                        f"[LOOP OVERRIDE: forced write_file]\n\n{forced_thought}"
                    )
                    usage["input_tokens"] = (
                        usage.get("input_tokens", 0)
                        + forced_usage.get("input_tokens", 0)
                    )
                    usage["output_tokens"] = (
                        usage.get("output_tokens", 0)
                        + forced_usage.get("output_tokens", 0)
                    )
                    usage["total_tokens"] = (
                        usage.get("total_tokens", 0)
                        + forced_usage.get("total_tokens", 0)
                    )
                    print(
                        f"[LOOP OVERRIDE] Forced action to: write_file "
                        f"({action_input.get('path')})"
                    )
                else:
                    print(
                        "[LOOP OVERRIDE] Could not force a valid write_file "
                        "(got test-file edit or no-op). Falling back to "
                        "hint-only escalation."
                    )
                    action, action_input = "read_file", {
                        "path": (
                            [
                                f for f in state.get("files_read", [])
                                if not _is_test_path(f)
                            ][-1:]
                            or [""]
                        )[0]
                    }
            loop_break_applied = True

        # Never edit after passing tests.
        if (
            state.get("test_passed")
            and action == "write_file"
        ):
            action = "finish"
            action_input = {
                "summary": "All tests already pass."
            }

        # Never rerun tests after they already passed.
        if (
            action == "run_tests"
            and state.get("test_passed")
        ):
            action = "finish"
            action_input = {
                "summary": "All tests pass successfully."
            }
# Prevent getting stuck rereading the same file.
        # This must run even after a loop-break -- gating it on
        # loop_break_applied was exactly what let the duplicate
        # read_file through in the calc.py trace.
        action, action_input = _avoid_stuck_reads(
            state,
            action,
            action_input,
        )

        # Prevent getting stuck repeating the same search_code query
        action, action_input = _avoid_stuck_search(
            state,
            action,
            action_input,
        )

        state["executor_token_usage"]["prompt_tokens"] += usage.get(
            "input_tokens", 0
        )

        # ---------------------------------------------------------
        # run_tests should never receive arguments
        # ---------------------------------------------------------
        if action == "run_tests":
            action_input = {}

        signature = _signature(action, action_input)

        state["executor_token_usage"]["completion_tokens"] += usage.get(
            "output_tokens", 0
        )
        state["executor_token_usage"]["total_tokens"] += usage.get(
            "total_tokens", 0
        )

        # ---------------------------------------------------------
        # Debug print AFTER overrides -- reflects the real action
        # ---------------------------------------------------------
        print("\n========== EXECUTOR ==========")
        print("Iteration :", state["iteration"] + 1)
        print("Thought   :", thought)
        print("Action    :", action)
        print("Input     :", action_input)
        print("==============================\n")

    except Exception as e:

        state["history"].append(
            {
                "thought": "Invalid model output",
                "action": "invalid",
                "action_input": {},
                "observation": f"{e}\n\n{raw[:500]}",
                "timestamp": time.time(),
                "tool_time": 0,
            }
        )

        state["last_action"] = "invalid"
        state["last_observation"] = raw[:500]

        state["iteration"] += 1
        return state


    # ---------------------------------------------------------
    # Finish action
    # ---------------------------------------------------------

    if action == "finish":

        remember(state, "tools_used", "finish")

        state["tool_calls"] += 1

        state["finished"] = True

        state["final_summary"] = action_input.get(
            "summary",
            "Task completed.",
        )

        state["next_action_hint"] = ""

        state["last_action"] = "finish"
        state["last_observation"] = state["final_summary"]

        state["iteration"] += 1

        state["execution_end"] = time.perf_counter()

        state["execution_time"] = (
            state["execution_end"] - state["execution_start"]
        )

        state["duration_seconds"] = (
            state["planning_time"]
            + state["execution_time"]
        )

        _update_git_info(state)

        _update_stats(state)


        return state

    # ---------------------------------------------------------
    # Prevent repeating identical failed actions
    # ---------------------------------------------------------

    previous_action = state.get("last_action", "")
    previous_observation = state.get("last_observation", "")


    if (
        previous_action == action
        and action != "run_tests"
        and previous_observation.startswith("Error")
    ):

        observation = (
            "Error: Previous identical action already failed. "
            "Choose another tool."
        )
        tool_time = 0.0

    else:
        if action == "write_file":

            has_patch = (
                "old_str" in action_input
                and "new_str" in action_input
            )

            has_content = "content" in action_input

            if "path" not in action_input or not (has_patch or has_content):

                observation = (
                    "WRITE_FILE INPUT ERROR\n"
                    "write_file requires:\n"
                    "- path\n"
                    "- content OR old_str/new_str\n"
                    "Read the file first if needed."
                )

                state["last_action"] = action
                state["last_observation"] = observation

                state["history"].append(
                    {
                        "thought": thought,
                        "action": action,
                        "action_input": action_input,
                        "observation": observation,
                        "timestamp": time.time(),
                        "tool_time": 0,
                    }
                )

                state["iteration"] += 1

                return state



        tool = TOOLS.get(action)
        tool_time = 0

        # ---------------------------------------------------------
        # Normalize tool inputs
        # ---------------------------------------------------------

        # run_tests should never receive arbitrary arguments
        if action == "run_tests":
            action_input = {}

        # ---------------------------------------------------------
        # Normalize and auto-correct file paths
        # ---------------------------------------------------------
        import os
        from difflib import get_close_matches

        if (
            action in ("read_file", "write_file")
            and "path" in action_input
        ):

            requested = action_input["path"].replace("\\", "/")

            files = [
                f.strip()
                for f in state["repo_listing"].splitlines()
                if f.strip()
            ]

            if requested not in files:

                match = get_close_matches(
                    requested,
                    files,
                    n=1,
                    cutoff=0.45,
                )

                if match:
                    print(
                        f"[Path Correction] {requested} -> {match[0]}"
                    )
                    requested = match[0]

            action_input["path"] = requested

        # ==========================
        # Duplicate-action prevention
        # ==========================

        skip_tool = False

        if (
            action == "read_file"
            and action_input.get("path") in state["files_read"]
            and action_input.get("path") not in state["files_modified"]
        ):
            action, action_input = _avoid_stuck_reads(
                state,
                action,
                action_input,
            )

            tool = TOOLS.get(action)

            skip_tool = False
            tool_time = 0.0


        elif (
            action == "list_files"
            and "list_files" in state["tools_used"]
        ):
            observation = (
                "Repository already listed. "
                "Choose another tool."
            )
            tool_time = 0.0
            skip_tool = True

        elif (
            action == "search_code"
            and _signature("search_code", action_input) in [
                h["signature"] for h in state.get("action_history", [])
            ]
        ):
            observation = (
                "Already searched with the same query. "
                "Choose another tool."
            )
            tool_time = 0.0
            skip_tool = True

        elif (
            action == "run_tests"
            and not state["code_changed_since_tests"]
            and state["tests_run"] > 0
        ):

            observation = (
                "Tests already ran with no code changes.\n"
                "Read the failing file or edit the code before running tests again."
            )

            state["next_action_hint"] = (
                "Do NOT run tests again.\n"
                "Fix the implementation."
            )

            skip_tool = True
            tool_time = 0.0
    

        if not skip_tool:
            # ---------------------------------------------------------
            # Validate file path before calling read/write tools
            # ---------------------------------------------------------
            if (
                action in ("read_file", "write_file")
                and "path" in action_input
            ):
                candidate = os.path.join(
                    state["repo_path"],
                    action_input["path"],
                )

                if not os.path.exists(candidate):

                    observation = (
                        f"Error: {action_input['path']} does not exist.\n\n"
                        f"Available files:\n"
                        f"{state['repo_listing']}"
                    )

                    state["next_action_hint"] = (
                        "Choose one of the listed files."
                    )

                    skip_tool = True



            if tool is None:

                observation = (
                    f"Error: Unknown tool '{action}'. "
                    f"Available tools: {list(TOOLS.keys())}"
                )

            else:

                try:

                    tool_start = time.perf_counter()

                    observation = tool(
                        repo_path=state["repo_path"],
                        **action_input,
                    )
                    if action == "write_file":
                        print(observation)

                        # Verify the file really changed
                        print(read_file(
                            repo_path=state["repo_path"],
                            path=action_input["path"]
                        ))

                    if action == "write_file":
                        state["next_action_hint"] = (
                            "Do NOT edit another file.\n"
                            "Run run_tests immediately."
                        )

                    tool_time = round(
                        time.perf_counter() - tool_start,
                        3,
                    )

                except Exception as e:

                    tool_time = round(
                        time.perf_counter() - tool_start,
                        3,
                    )

                    observation = f"Error: {e}"
    # ---------------------------------------------------------
    # Update state
    # ---------------------------------------------------------

    state["last_action"] = action
    state["last_observation"] = observation
    # Successful write -> force verification next iteration.
    if (
        action == "write_file"
        and not observation.startswith("Error")
    ):
        state["last_action"] = "successful_write"


    remember(state, "tools_used", action, unique=False)
    remember(state, "tool_sequence", action, unique=False)


    state["tool_calls"] += 1

    if action == "read_file" and "path" in action_input:
        remember(state, "files_read", action_input["path"])
    if action == "search_code":
        remember(
            state,
            "search_history",
            action_input.copy(),
            unique=True,
        )
    if action == "write_file" and "path" in action_input:
        write_succeeded = not observation.startswith("Error")
        if write_succeeded:
        
            remember(
                state,
                "files_modified",
                action_input["path"],
            )

            state["code_changed_since_tests"] = True

            old = action_input.get("old_str", "").strip()
            new = action_input.get("new_str", "").strip()

            if old and new:
                state["fix_applied"] = (
                    f"Changed '{old}' to '{new}' in {action_input['path']}."
                )
            else:
                state["fix_applied"] = (
                    f"Modified {action_input['path']}."
                )

            state["next_action_hint"] = (
                "Code successfully modified.\n"
                "Your next action should be run_tests."
            )
        else:

            state["next_action_hint"] = (
                "The write failed.\n"
                "Read the error carefully.\n"
                "Do not repeat the same patch."
            )

    if action == "run_tests" and not skip_tool:

        state["tests_run"] += 1
        state["code_changed_since_tests"] = False
        state["test_passed"] = (
            "passed" in observation.lower()
            and "failed" not in observation.lower()
        )
        state["test_output"] = observation

        if state["test_passed"]:
            state["finished"] = True
            state["final_summary"] = "Successfully fixed the bug and all tests pass."


            # -----------------------------
            # Infer root cause and fix
            # -----------------------------

            if state["history"]:

                for step in reversed(state["history"]):

                    obs = step.get("observation", "")

                    if "FAILED" in obs or "assert" in obs:

                        state["root_cause"] = (
                            obs.splitlines()[0][:200]
                        )

                        break


            state["next_action_hint"] = (
                "All tests passed."
            )
        else:
            state["next_action_hint"] = (
                "Tests are still failing.\n"
                "Read the failure output carefully.\n"
                "Only edit the code responsible for the failure.\n"
                "After fixing it, run_tests again."
            )

    elif action == "run_tests" and skip_tool:
        state["next_action_hint"] = (
            "Tests already ran with no code change since. "
            "Do not call run_tests again -- make a code edit first."
        )

    state["history"].append(
        {
            "thought": thought,
            "action": action,
            "action_input": action_input,
            "observation": observation,
            "timestamp": time.time(),
            "tool_time": tool_time,
        }
    )

    # ---------------------------------------------------------
    # Loop detection (after latest observation)
    # ---------------------------------------------------------

    history = state.setdefault("action_history", [])

    if action == "run_tests":
        action_input = {}

    signature = _signature(action, action_input)

    history.append(
        {
            "signature": signature,
            "observation": observation,
        }
    )

    # Keep only the most recent 20 actions
    history[:] = history[-20:]

    recent = history[-3:]

    repeat_count = sum(
        1
        for item in recent
        if item["signature"] == signature
        and item["observation"] == observation
    )

    state["repeat_count"] = repeat_count

    if repeat_count >= 2:

        print(
            "\n[Loop Detector] "
            "Detected repeated action with identical observation.\n"
        )

        state["loop_detected"] = True

        if action == "run_tests":
            state["next_action_hint"] = (
                "The tests have already been run with identical output.\n"
                "Do NOT run them again.\n"
                "Read or modify the relevant file."
            )

        elif action == "search_code":
            state["next_action_hint"] = (
                "Search results aren't changing.\n"
                "Read the source file directly."
            )

        elif action == "read_file":
            state["next_action_hint"] = (
                "The file has already been read.\n"
                "Patch it or inspect the test."
            )

        else:
            state["next_action_hint"] = _describe_loop(
                state,
                action,
                action_input,
            )

        print("\n[Loop Detector] Detected repeated action with identical observation.\n")

        state["loop_detected"] = True

        state["next_action_hint"] = _describe_loop(state, action, action_input)

    else:
        state["loop_detected"] = False

    state["iteration"] += 1

    # ---------------------------------------------------------
    # Collect Git information
    # ---------------------------------------------------------

    if action in ("write_file", "finish"):
        _update_git_info(state)

    # ---------------------------------------------------------
    # Update execution duration
    # ---------------------------------------------------------

    state["execution_end"] = time.perf_counter()

    state["execution_time"] = (
        state["execution_end"] - state["execution_start"]
    )

    state["duration_seconds"] = (
        state["planning_time"]
        + state["execution_time"]
    )
    # ---------------------------------------------------------
    # Update statistics
    # ---------------------------------------------------------

    _update_stats(state)

    # ---------------------------------------------------------
    # Done
    # ---------------------------------------------------------

    return state