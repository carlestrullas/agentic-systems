"""
Step 1: an LLM call, and why an agent needs to keep the messages.

First a single call to the model, then the `Agent` class, which keeps the
conversation so that a second question can refer to the first one.

Usage:
    python 01_chat_memory.py
    python 01_chat_memory.py --model gpt-4o-mini
"""

import argparse
from pathlib import Path

from dotenv import load_dotenv

from agent import Agent
from llm import build_llm

HERE = Path(__file__).parent


def main() -> None:
    load_dotenv(HERE / ".env")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="Override MODEL from .env for this run.")
    args = parser.parse_args()

    llm = build_llm(args.model)

    print("── 1. One call: the model only sees what we send ──")
    print(llm.chat([{"role": "user", "content": "What is agentic AI? Explain in 50 words."}]))

    print("\n── 2. The Agent keeps the history ──")
    agent = Agent(llm, system="You are a helpful assistant. Keep answers short.")
    print("User: What is agentic AI?")
    print("Assistant:", agent.complete("What is agentic AI?"))
    print("\nUser: What was my last message?")
    print("Assistant:", agent.complete("What was my last message?"))

    print(f"\n── 3. What is actually sent to the model: {len(agent.messages)} messages ──")
    for m in agent.messages:
        print(f"[{m['role']}] {m['content'][:80]!r}")


if __name__ == "__main__":
    main()
