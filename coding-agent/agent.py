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
Use the tools to list files, read files, write source files, and run tests.
Stop only after run_tests reports exit_code=0."""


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
                "content": "Tests have not passed yet. Keep using the tools until run_tests reports exit_code=0.",
            }
        )

    print(f"\nStopped after {MAX_ITERATIONS} turns.")
    return False


if __name__ == "__main__":
    raise SystemExit(0 if run_agent() else 1)
