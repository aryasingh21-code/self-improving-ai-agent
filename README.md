# Self-Improving AI Agent

A modular AI agent that can **plan tasks, execute actions through tools, evaluate its own performance, store useful experience, and use past experience to improve future task execution**.

Built with **LangGraph, Ollama, Python, and a custom evaluation/benchmarking framework**.

---

## Overview

Most LLM agents follow a simple loop:

> **Prompt → LLM → Answer**

This project explores a different approach:

> **Task → Planning → Execution → Criticism → Reflection → Memory → Improved Planning**

The agent is designed to learn from previous attempts rather than treating every task as an isolated interaction.

It can:

* Break complex tasks into executable steps
* Select and execute tools
* Inspect and modify files
* Run tests against repositories
* Evaluate task outcomes
* Critique failures and identify improvements
* Store useful experiences in persistent memory
* Retrieve relevant past experiences during future planning
* Iterate on a task when the result does not meet the required criteria
* Measure performance through a dedicated benchmark suite

---

## Architecture

```text
                         ┌──────────────────┐
                         │      User Task   │
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │     Planner      │
                         │                  │
                         │ Creates task     │
                         │ execution plan   │
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │     Executor     │
                         │                  │
                         │ Uses tools to    │
                         │ perform actions  │
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │      Critic      │
                         │                  │
                         │ Evaluates result │
                         │ and identifies   │
                         │ weaknesses       │
                         └────────┬─────────┘
                                  │
                         ┌────────┴─────────┐
                         │                  │
                    Successful?          Failed?
                         │                  │
                         ▼                  ▼
                      Finish        ┌────────────────┐
                                    │   Reflection   │
                                    │                │
                                    │ Extract useful │
                                    │ experience     │
                                    └───────┬────────┘
                                            │
                                            ▼
                                    ┌────────────────┐
                                    │     Memory     │
                                    │                │
                                    │ Store/retrieve │
                                    │ past experience│
                                    └───────┬────────┘
                                            │
                                            ▼
                                    ┌────────────────┐
                                    │ Improved Plan  │
                                    └───────┬────────┘
                                            │
                                            └──────► Executor
```

The workflow is orchestrated using **LangGraph**, allowing the agent to move between planning, execution, evaluation, reflection, and memory-driven replanning.

---

## Core Components

### 1. Planner

The planner converts the user's task into an executable plan.

It considers:

* The current task
* Available tools
* Previous relevant experiences
* Constraints and expected outcomes

The planner is responsible for deciding **what should be done next** rather than directly performing the task.

---

### 2. Executor

The executor carries out the generated plan using the available tools.

Depending on the task, the agent can:

* Read files
* Search source code
* List repository contents
* Write or modify files
* Execute tests
* Run shell commands

This creates a practical environment where the agent can interact with a real codebase instead of only generating text.

---

### 3. Critic & Evaluation

After execution, the agent evaluates the result.

The critic considers whether:

* The task was completed correctly
* The expected output was produced
* Tests passed
* The implementation satisfies the task requirements
* Additional iterations are necessary

This evaluation determines whether the agent should **finish or continue improving its solution**.

---

### 4. Reflection

When an attempt fails or can be improved, the reflection component extracts useful information from the experience.

Instead of simply recording:

```text
Task failed.
```

the system attempts to capture information such as:

```text
What was attempted?
What went wrong?
Why did it fail?
What should be done differently next time?
```

This converts individual task executions into reusable experience.

---

### 5. Persistent Memory

The agent maintains a persistent memory store containing useful experiences from previous tasks.

Relevant memories can be retrieved during planning so that the agent does not repeatedly make the same mistakes.

Conceptually:

```text
Previous Experience
        ↓
     Memory
        ↓
Relevant Retrieval
        ↓
     Planner
        ↓
Better Plan
```

The project also includes memory migration and reflection utilities for maintaining the memory system.

---

## Tool System

The agent interacts with the environment through modular tools.

Current tools include:

| Tool           | Purpose                           |
| -------------- | --------------------------------- |
| `list_files`   | Explore repository structure      |
| `repo_listing` | Inspect repository contents       |
| `read_file`    | Read source files                 |
| `search_code`  | Search code for relevant patterns |
| `write_file`   | Create or modify files            |
| `run_tests`    | Execute repository tests          |
| `shell_tool`   | Execute shell commands            |

This tool-based architecture allows the agent to operate on actual software repositories.

---

## Evaluation Framework

A major part of the project is the custom evaluation framework.

Instead of evaluating the agent only through subjective inspection, the project provides reproducible tasks and test repositories.

Example evaluation repositories include:

```text
eval/
├── api_repo/
├── calculator_repo/
├── cli_repo/
├── parser_repo/
└── sample_repo/
```

Each repository contains tasks and tests that allow the agent's performance to be measured.

The evaluation system can examine metrics such as:

* Task success rate
* Number of iterations
* Execution time
* Tool calls
* Memory retrieval rate
* Memory reuse rate
* Evaluation score

---

## Benchmark Dashboard

The project includes a benchmark dashboard for visualizing agent performance.

Example metrics include:

```text
Success Rate
Average Score
Average Iterations
Average Execution Time
Average Tool Calls
Memory Retrieval Rate
Memory Reuse Rate
```

These measurements make it possible to compare agent behavior across tasks and evaluate whether memory and iterative improvement actually contribute to performance.

---

## Project Structure

```text
self_improving_agent/
│
├── agent/
│   ├── critic.py
│   ├── executor.py
│   ├── graph.py
│   ├── planner.py
│   ├── prompts.py
│   ├── state.py
│   │
│   └── prompts/
│       ├── critic_prompt.py
│       ├── executor_prompt.py
│       ├── planner_prompt.py
│       └── tool_descriptions.py
│
├── tools/
│   ├── list_files.py
│   ├── read_file.py
│   ├── repo_listing.py
│   ├── run_tests.py
│   ├── search_code.py
│   ├── shell_tool.py
│   └── write_file.py
│
├── memory/
│   ├── memory_store.py
│   └── reflection.py
│
├── eval/
│   ├── api_repo/
│   ├── calculator_repo/
│   ├── cli_repo/
│   ├── parser_repo/
│   └── sample_repo/
│
├── dashboard/
│   ├── dashboard.py
│   ├── loader.py
│   ├── metrics.py
│   └── plots.py
│
├── benchmark_dashboard/
│
├── benchmark.py
├── benchmark_tasks.json
├── config.py
├── main.py
├── migrate_memory.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Tech Stack

* **Python**
* **LangGraph** — agent workflow orchestration
* **Ollama** — local LLM inference
* **Qwen2.5-Coder 7B** — default coding model
* **Nomic Embed Text** — embeddings for memory retrieval
* **Pytest** — repository evaluation
* **Matplotlib / Python** — benchmark visualization

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/aryasingh21-code/self-improving-ai-agent.git
cd self-improving-ai-agent
```

### 2. Create a virtual environment

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Install and run Ollama

Install Ollama and make sure the Ollama server is running.

Then pull the default model:

```bash
ollama pull qwen2.5-coder:7b
```

For memory embeddings:

```bash
ollama pull nomic-embed-text
```

### 5. Configure environment variables

Create a `.env` file from the example:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Example configuration:

```env
OLLAMA_MODEL=qwen2.5-coder:7b
OLLAMA_BASE_URL=http://localhost:11434
MAX_ITERATIONS=8
REPO_PATH=./eval/sample_repo
```

### 6. Run the agent

```bash
python main.py
```

---

## Running the Benchmark

The project includes a benchmark suite for evaluating the agent across predefined tasks.

Run:

```bash
python benchmark.py
```

The benchmark evaluates the agent across repository-based coding tasks and records performance metrics.

Generated results can then be visualized using the dashboard components.

---

## Design Philosophy

The project is built around three ideas:

### Agents should act

An agent should interact with its environment through tools rather than only generate suggestions.

### Agents should evaluate themselves

Execution alone is not enough. The agent needs feedback to determine whether its solution actually worked.

### Agents should learn from experience

A failed attempt should provide information that can improve future attempts.

Therefore, the central loop is:

```text
Plan
 ↓
Act
 ↓
Evaluate
 ↓
Reflect
 ↓
Remember
 ↓
Retrieve
 ↓
Improve
 ↓
Act Again
```

---

## Current Limitations

This project is an experimental framework rather than a production-grade autonomous coding system.

Current limitations include:

* Local LLM inference depends on available hardware
* Agent performance depends heavily on model capabilities
* Memory retrieval quality depends on stored experiences and embeddings
* Evaluation tasks are currently limited to the included repositories
* Long-horizon planning can still require multiple iterations
* Tool execution requires appropriate sandboxing for untrusted environments

---

## Future Improvements

Potential extensions include:

* More sophisticated memory ranking and forgetting
* Automatic prompt optimization
* Experience clustering
* Multi-agent planning and criticism
* Parallel tool execution
* Improved task decomposition
* More diverse benchmark repositories
* Automated experiment tracking
* Model comparison across benchmarks
* Containerized sandbox execution
* Learning from benchmark failures automatically

---

## Why This Project?

The goal is to explore how an LLM-based coding agent can move beyond one-shot generation toward a system that **measures its own performance, remembers useful experience, and uses that experience to improve future decisions**.

Rather than treating the LLM as the entire system, the project focuses on the engineering around the model:

**planning + tools + evaluation + memory + reflection + iterative optimization.**

---

## Author

**Arya Singh**

Computer Science Undergraduate
National Institute of Technology, Andhra Pradesh

GitHub: [@aryasingh21-code](https://github.com/aryasingh21-code)
