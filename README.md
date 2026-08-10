# Self-Improving Coding Agent — Phase 1

An autonomous coding agent, built with **LangGraph** and a **local Ollama model**
(`qwen2.5-coder:7b`), that can read a repository, decide which tool to use, edit files,
run tests, and repeat until the task is solved (or it runs out of iterations).

## What it does (Phase 1)

```
task (natural language) ──▶ planner ──▶ executor ──┐
                                           ▲          │ (loop until "finish"
                                           └──────────┘  or max_iterations)
                                                      ▼
                                          plan + full trace + test output
```

- **Planner** — asks the LLM for a short step-by-step plan based on the task and a
  listing of the repo's files.
- **Executor** — a ReAct loop. Each turn, the LLM sees the task, the plan, and the
  history of everything it's done so far, and responds with exactly one JSON action.
  That action is executed as a real tool call, and the observation is fed back in on
  the next turn.
- **Tools**:
  - `read_file` — read a file with line numbers
  - `write_file` — overwrite a file, or patch it via exact `old_str` → `new_str`
  - `search_code` — grep-like search across the repo
  - `run_tests` — runs `pytest` (whole suite or a specific path)
  - `shell` — run an arbitrary shell command in the repo root
  - `finish` — the agent calls this itself when done

The graph loops on the executor node via a conditional edge (`should_continue`) until
the agent calls `finish` or hits `max_iterations`.

## Setup

```bash
cd self_improving_agent
python -m venv .venv && source .venv/bin/activate   # or your preferred env manager
pip install -r requirements.txt

cp .env.example .env
# edit .env if you want a different model / iteration cap

ollama pull qwen2.5-coder:7b   # if you haven't already
ollama serve                  # make sure the Ollama server is running
```

## Try it on the included sample repo

`eval/sample_repo/calc.py` ships with a deliberate bug (`add` subtracts instead of
adding), and `test_calc.py` will fail until it's fixed.

```bash
python main.py "Fix the failing tests in this repository." --repo eval/sample_repo
```

You should see:
1. A generated plan (inspect files → find bug → fix → test).
2. A step-by-step trace: `read_file(calc.py)` → `write_file(...)` patch → `run_tests`.
3. A final summary and the last test output (ideally `PASSED`).

Run it on any other repo by pointing `--repo` at it:

```bash
python main.py "Add input validation to the login endpoint" --repo /path/to/your/repo
```

## Notes & guardrails

- `read_file` / `write_file` / `search_code` refuse to touch paths outside `--repo`.
- `shell` blocks a short list of catastrophically destructive commands, but it is
  **not a sandbox** — only point the agent at repos/environments you're comfortable
  letting an LLM run shell commands in.
- If the model returns malformed JSON, the executor logs it as a failed step and lets
  the loop continue (the model usually self-corrects on the next turn) rather than
  crashing the whole run.

## Roadmap

- **Phase 2** — Critic agent that scores each attempt, JSON run logs, metrics.
- **Phase 3** — ChromaDB memory of past successful fixes, retrieval-augmented planning.
- **Phase 4** — Reflexion loop (multi-attempt improvement), benchmark suite of
  20–50 tasks, Streamlit dashboard showing improvement over iterations.

Also on the "make it stronger for SDE applications" list: git integration (auto-commit
successful fixes), a diff viewer for patches, Docker isolation for the executed code,
and YAML-configurable tool sets — good candidates for `agent/optimizer.py` and
`dashboard/app.py` once Phase 1 is solid.
