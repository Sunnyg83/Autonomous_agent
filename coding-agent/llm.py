"""Send a conversation to the local Ollama model.

Without tools, the model can only reply with text.
With tools, it may reply with text or with a tool call. A tool call is a
request. This file does not run the tool. tools.py does that.
"""

import sys
from dataclasses import dataclass, field

from ollama import chat

from config import MODEL, TEMPERATURE


@dataclass
class ToolCall:
    name: str
    arguments: dict


@dataclass
class ModelReply:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    message: dict = field(default_factory=dict)


def complete(messages: list[dict], tools: list[dict] | None = None) -> ModelReply:
    kwargs = {
        "model": MODEL,
        "messages": messages,
        "options": {"temperature": TEMPERATURE},
    }
    if tools:
        kwargs["tools"] = tools
    response = chat(**kwargs)
    message = response.message
    calls = []
    for call in message.tool_calls or []:
        calls.append(
            ToolCall(
                name=call.function.name,
                arguments=dict(call.function.arguments or {}),
            )
        )
    assistant = {"role": "assistant", "content": message.content or ""}
    if calls:
        assistant["tool_calls"] = [
            {
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in calls
        ]
    return ModelReply(
        content=message.content or "",
        tool_calls=calls,
        message=assistant,
    )


def main() -> None:
    prompt = " ".join(sys.argv[1:]).strip()
    if not prompt:
        prompt = "In one sentence, what is a coding agent?"
    reply = complete([{"role": "user", "content": prompt}])
    print(reply.content)


if __name__ == "__main__":
    main()
