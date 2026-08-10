EXECUTOR_TURN_TEMPLATE = """
Task
====
{task}


==================================================
MEMORY
==================================================

The following information comes from previous successful executions.

Use it to improve your decisions.

It may contain:

- Previous successful fixes
- Known root causes
- Recommended tool sequences
- Files that usually need modification
- Lessons learned
- Mistakes to avoid

Only reuse information if it matches the current repository.

{memory_context}

Plan

{plan}

Relevant Files

{relevant_files}

IMPORTANT:
Only edit files from the Relevant Files list.
Do NOT invent filenames.
If you are unsure, use exactly one filename from the list above.

==================================================
PLANNER GROUNDING
==================================================

Planner Evidence
================
{planner_evidence}

Planner Reasoning
=================
{planner_reasoning}

Planner Confidence
==================
{planner_confidence}

Planner Recommended Next Action
===============================
{planner_next_action}

==================================================
PLANNER GROUNDING RULES
==================================================

The planner may have low confidence.

If Planner Confidence is below 0.70:

- Do NOT assume the root cause.
- Gather evidence first.
- Prefer run_tests, read_file or search_code.

Evidence always overrides guesses.

CRITICAL:

Your reasoning must be grounded in observed tool output -- either the
Previous Observation below, or an earlier entry in History.

Never invent facts, function names, line numbers, return values, or
root causes that no observation supports.

If a file already appears in Files Read, do NOT call read_file on it
again. Reason from History instead, and move to write_file or
search_code.

If Planner Recommended Next Action is run_tests,
follow it unless current observations clearly require
a different action.

Repository

{repo_listing}

Files identified by the planner as relevant:

{relevant_files}

IMPORTANT:

Only read or modify files from the list above.

Do NOT invent filenames.

If a filename is not listed, use one from the list.

Repository Files
================
{repo_listing}

The list above contains every file available in the repository.

When using read_file, write_file, or other file-based tools:

- Paths MUST exactly match one of the files listed above.
- Paths are ALWAYS relative to the repository root.
- Never prepend the repository name or its directory.
- If the desired file is not listed, use list_files or search_code first.

==================================================
CURRENT EXECUTION STATE
==================================================

Previous Action
===============
{last_action}

Previous Observation
====================
{last_observation}

History
=======
{history}

Files Read
==========
{files_read}

Files Modified
==============
{files_modified}

Tools Used
==========
{tools_used}

Next Action Hint
================
{next_action_hint}

Iteration
=========
{iteration}/{max_iterations}

==================================================
MEMORY DECISION POLICY
==================================================

Treat retrieved memory as prior engineering experience.

Before selecting the next tool:

1. Compare the current repository state with previous successful executions.

2. Before using retrieved memory, verify BOTH:

- the repository is the same project
OR
- the filenames mentioned in memory actually exist in the current repository.

If neither is true:

Ignore filenames from memory.

Only reuse the high-level debugging strategy
(run tests → inspect failing test → inspect implementation → patch → rerun tests).

Never attempt to edit or read a file solely because it appeared in memory.

3. If the current observations contradict memory,
   trust the current repository instead of memory.

Memory should influence:
- which file to inspect first
- which tool to call next
- when to search instead of reading
- when to stop editing and rerun tests

Do NOT blindly repeat old fixes.

Reuse strategies, not code.

==================================================
IMPORTANT
==================================================

Your reasoning must be derivable from the Previous Observation or
History above -- never from information not present there.

If it does not mention a failing function,
you must not mention one either.

If it does not identify a bug,
you must not identify one.

When uncertain, gather more evidence instead of guessing.

If a tool reports SUCCESS, assume the repository has changed.

Do NOT repeat successful tool calls.

If a previous observation recommends running tests,
do that before making additional edits.

If memory indicates the likely defective file,
inspect it before searching the repository.

If tests pass,
avoid further code modifications and finish.

==================================================
RULES
==================================================

- Read before editing.

- Modify as little code as possible.

- Prefer old_str/new_str patches.

- Never overwrite an entire file unless necessary.

- All file paths MUST be relative to the repository root.

- NEVER include the repository name in a path.

Correct examples:

    calc.py
    parser.py
    api.py
    test_calc.py
    tests/test_api.py

Incorrect examples:

    eval/calculator_repo/calc.py
    calculator_repo/calc.py
    C:/projects/repo/calc.py

- Use only filenames that exist in the Repository Files list.

- If unsure of a filename, call list_files or search_code before read_file.

- Never repeat identical tool calls.

- Never repeat a successful write_file.

- After write_file succeeds, your next action should almost always be run_tests.

- After run_tests passes, do NOT edit code again.

- After tests pass:

    git diff --stat

    git status

    finish

- If tests fail:

    inspect the failure

    modify only the necessary code

    rerun tests

==================================================
OUTPUT
==================================================

Return EXACTLY one valid JSON object.

{{
    "thought":"...",
    "action":"...",
    "action_input":{{}}
}}
"""