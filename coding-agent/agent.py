"""The agent loop.

The model chooses a tool. This file keeps the conversation, runs the tool,
appends the result, and repeats until the tests pass or the turn limit is hit.
"""

from config import MAX_ITERATIONS
from llm import complete
from tools import TOOL_SCHEMAS, run_tool

TASK = "Find and fix the bug in this repository and verify that all tests pass."

SYSTEM = """You are a coding agent working only inside the workspace.
Fix the bug in the source code. Do not edit test files.
The expected value in a test is correct. If a test fails, the source code is wrong.
Search before editing. Use list_dir and search_files to find the right file, then read_file.
Prefer replace_in_file for a small fix. Use write_file only when a full rewrite is needed.
If a test edit is refused, fix the source file that produced the wrong result.
Run run_tests after the edit. Stop only after run_tests reports exit_code=0."""


def tests_passed(result: str) -> bool:
    return result.splitlines()[0] == "exit_code=0" if result else False


def run_agent() -> bool:
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": TASK},
    ]
    passed = False

    for turn in range(1, MAX_ITERATIONS + 1):
        print(f"\n--- turn {turn} ---")
        reply = complete(messages, tools=TOOL_SCHEMAS)
        messages.append(reply.message)

        if reply.tool_calls:
            for call in reply.tool_calls:
                print(f"tool: {call.name} {call.arguments}")
                result = run_tool(call.name, call.arguments)
                print(result)
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": call.name,
                        "content": result,
                    }
                )
                if call.name == "run_tests" and tests_passed(result):
                    passed = True
            if passed:
                print("\nTests passed.")
                return True
            continue

        print(reply.content or "(no text)")
        if passed:
            print("\nTests passed.")
            return True
        messages.append(
            {
                "role": "user",
                "content": "Tests have not passed yet. The test expectation is correct. Fix the source code, do not edit tests, then run_tests until it reports exit_code=0.",
            }
        )

    print(f"\nStopped after {MAX_ITERATIONS} turns.")
    return False


if __name__ == "__main__":
    raise SystemExit(0 if run_agent() else 1)
