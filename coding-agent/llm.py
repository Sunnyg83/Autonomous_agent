"""Send a conversation to the local Ollama model and return its text reply.

Ollama keeps no memory of its own. Whatever is in `messages` is the whole
conversation for this call. A message is a dict with "role" and "content".
"""

import sys

from ollama import chat

from config import MODEL, TEMPERATURE


def complete(messages: list[dict]) -> str:
    response = chat(
        model=MODEL,
        messages=messages,
        options={"temperature": TEMPERATURE},
    )
    return response.message.content


def main() -> None:
    prompt = " ".join(sys.argv[1:]).strip()
    if not prompt:
        prompt = "In one sentence, what is a coding agent?"
    reply = complete([{"role": "user", "content": prompt}])
    print(reply)


if __name__ == "__main__":
    main()
