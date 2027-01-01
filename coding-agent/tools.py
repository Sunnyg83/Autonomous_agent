"""The actions the model is allowed to request.

The model only names a tool and its arguments. These functions are the code
that actually reads the disk, writes a file, searches, or runs pytest.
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


class ListDirArgs(BaseModel):
    path: str = "."


class SearchFilesArgs(BaseModel):
    query: str = Field(min_length=1)


class ReplaceInFileArgs(BaseModel):
    path: str = Field(min_length=1)
    old: str = Field(min_length=1)
    new: str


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
            "name": "list_dir",
            "description": "List the folders and files in one workspace directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Directory path relative to the workspace. Use . for the workspace root.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_files",
            "description": "Search workspace files for a text query and return matching paths and line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Text to find, such as a function name from a failing test.",
                    }
                },
                "required": ["query"],
            },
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
                        "description": "File path relative to the workspace, such as shop/pricing.py.",
                    }
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "replace_in_file",
            "description": "Replace one exact snippet in a source file. The old text must appear exactly once. Test files cannot be changed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the workspace, such as shop/pricing.py.",
                    },
                    "old": {
                        "type": "string",
                        "description": "The exact text to replace. It must appear exactly once.",
                    },
                    "new": {
                        "type": "string",
                        "description": "The replacement text.",
                    },
                },
                "required": ["path", "old", "new"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Replace one source file inside the workspace with new full text. Prefer replace_in_file for a small fix. Test files cannot be changed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "File path relative to the workspace, such as shop/pricing.py.",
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


def should_skip(path: Path) -> bool:
    return any(part in SKIP_NAMES for part in path.parts)


def list_dir(path: str = ".") -> str:
    target = resolve_in_workspace(path)
    if not target.is_dir():
        raise ValueError(f"Directory not found: {path}")
    workspace = WORKSPACE.resolve()
    names = []
    for item in sorted(target.iterdir()):
        if should_skip(item):
            continue
        relative = str(item.relative_to(workspace))
        names.append(relative + "/" if item.is_dir() else relative)
    if not names:
        return f"{path} is empty."
    return "\n".join(names)


def search_files(query: str) -> str:
    workspace = WORKSPACE.resolve()
    matches = []
    for item in sorted(workspace.rglob("*")):
        if should_skip(item) or not item.is_file():
            continue
        try:
            lines = item.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(lines, start=1):
            if query in line:
                relative = item.relative_to(workspace)
                matches.append(f"{relative}:{number}: {line.strip()}")
                if len(matches) >= 40:
                    return "\n".join(matches)
    if not matches:
        return f"No matches for: {query}"
    return "\n".join(matches)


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


def replace_in_file(path: str, old: str, new: str) -> str:
    target = resolve_in_workspace(path)
    if is_test_path(target):
        raise ValueError(f"Refusing to modify test file: {path}")
    if not target.is_file():
        raise ValueError(f"File not found: {path}")
    text = target.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 0:
        raise ValueError(f"Snippet not found in {path}")
    if count > 1:
        raise ValueError(f"Snippet appears {count} times in {path}. Make old unique.")
    target.write_text(text.replace(old, new, 1), encoding="utf-8")
    return f"Replaced 1 occurrence in {path}."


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
        if name == "list_dir":
            args = ListDirArgs.model_validate(arguments)
            return list_dir(args.path)
        if name == "search_files":
            args = SearchFilesArgs.model_validate(arguments)
            return search_files(args.query)
        if name == "read_file":
            args = ReadFileArgs.model_validate(arguments)
            return read_file(args.path)
        if name == "replace_in_file":
            args = ReplaceInFileArgs.model_validate(arguments)
            return replace_in_file(args.path, args.old, args.new)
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
