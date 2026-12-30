"""The four actions the model is allowed to request.

The model only names a tool and its arguments. These functions are the code
that actually reads the disk, writes a file, or runs pytest.
"""

import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from config import TEST_TIMEOUT_SECONDS, WORKSPACE

SKIP_NAMES = {"__pycache__", ".pytest_cache"}


class ReadFileArgs(BaseModel):
    path: str = Field(min_length=1)


class WriteFileArgs(BaseModel):
    path: str = Field(min_length=1)
    content: str


TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "List every file in the workspace repository.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read the full text of one file inside the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the workspace, such as calculator.py.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Replace one source file inside the workspace with new full text. Test files cannot be changed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the workspace, such as calculator.py.",
                    },
                    "content": {
                        "type": "string",
                        "description": "The complete new contents of the file.",
                    },
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_tests",
            "description": "Run the workspace test suite and return the pytest output and exit code.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def resolve_in_workspace(path: str) -> Path:
    workspace = WORKSPACE.resolve()
    candidate = (workspace / path).resolve()
    if not candidate.is_relative_to(workspace):
        raise ValueError(f"Path is outside the workspace: {path}")
    return candidate


def list_files() -> str:
    workspace = WORKSPACE.resolve()
    names = []
    for item in sorted(workspace.rglob("*")):
        if any(part in SKIP_NAMES for part in item.parts):
            continue
        if item.is_file():
            names.append(str(item.relative_to(workspace)))
    if not names:
        return "The workspace is empty."
    return "\n".join(names)


def read_file(path: str) -> str:
    target = resolve_in_workspace(path)
    if not target.is_file():
        raise ValueError(f"File not found: {path}")
    return target.read_text(encoding="utf-8")


def is_test_path(path: Path) -> bool:
    relative = path.resolve().relative_to(WORKSPACE.resolve())
    return "tests" in relative.parts or path.name.startswith("test_")


def write_file(path: str, content: str) -> str:
    target = resolve_in_workspace(path)
    if is_test_path(target):
        raise ValueError(f"Refusing to modify test file: {path}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.parent.resolve().is_relative_to(WORKSPACE.resolve()):
        raise ValueError(f"Path is outside the workspace: {path}")
    target.write_text(content, encoding="utf-8")
    return f"Wrote {path} ({len(content)} characters)."


def run_tests() -> str:
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=WORKSPACE,
        capture_output=True,
        text=True,
        timeout=TEST_TIMEOUT_SECONDS,
    )
    output = (completed.stdout + completed.stderr).strip()
    return f"exit_code={completed.returncode}\n{output}"


def run_tool(name: str, arguments: dict | None) -> str:
    arguments = arguments or {}
    try:
        if name == "list_files":
            if arguments:
                raise ValueError("list_files takes no arguments.")
            return list_files()
        if name == "read_file":
            args = ReadFileArgs.model_validate(arguments)
            return read_file(args.path)
        if name == "write_file":
            args = WriteFileArgs.model_validate(arguments)
            return write_file(args.path, args.content)
        if name == "run_tests":
            if arguments:
                raise ValueError("run_tests takes no arguments.")
            return run_tests()
        raise ValueError(f"Unknown tool: {name}")
    except (ValidationError, ValueError, OSError, subprocess.TimeoutExpired) as error:
        return f"Tool error: {error}"
