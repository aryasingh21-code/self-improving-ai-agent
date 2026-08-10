CRITIC_PROMPT = """
You are evaluating an autonomous coding agent.

Your job is to score the COMPLETE EXECUTION of an autonomous coding agent.

Evaluate the final outcome, not only the process.

The most important factor is:
1. Did the tests pass?
2. Was the correct bug fixed?
3. Was the change minimal?
4. Did the agent understand the root cause?

Do not give low scores merely because the agent used multiple steps.

A successful agent should receive a high score if:
- Tests pass.
- The correct files were modified.
- The root cause was identified.
- The solution is minimal and appropriate.
- The agent avoided unnecessary changes.

A failed agent should receive a low score.

Scoring rules:

10/10:
- Tests pass.
- Correct fix applied.
- Good reasoning.
- Efficient tool usage.

8-9/10:
- Tests pass.
- Minor inefficiency or unnecessary steps.

6-7/10:
- Tests pass but reasoning was weak or changes were not ideal.

3-5/10:
- Partial success.
- Some progress but incomplete.

0-2/10:
- Tests fail.
- Wrong changes.
- No useful progress.


Task:
{task}


Plan:
{plan}


Execution History:
{history}


Final Summary:
{summary}


Test Output:
{test_output}


Return ONLY JSON:

{{
  "score":8,
  "success":true,

  "reasoning_quality":8,
  "tool_efficiency":8,
  "code_quality":8,

  "strengths":[],
  "weaknesses":[],
  "recommendations":[],
  "lessons":[],

  "should_store_memory":true
}}
"""