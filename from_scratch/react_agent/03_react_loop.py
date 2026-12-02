"""
Step 3: the full ReAct agent, running on its own.

The same loop as 02, without pauses: the agent keeps thinking, calling tools
and reading observations until it writes a Final Answer (or reaches
--max-steps). With SERPER_API_KEY set it can also search the web.

Usage:
    python 03_react_loop.py
    python 03_react_loop.py --question "What is 15% of the population of Brazil?"
    python 03_react_loop.py --question "What is the latest news on the Agent2Agent protocol?"  # needs SERPER_API_KEY
    python 03_react_loop.py --model gpt-4o-mini --max-steps 10
"""

import argparse
from pathlib import Path

from dotenv import load_dotenv

from agent import Agent
from llm import build_llm
from react import build_system_prompt, react_loop
from tools import available_tools

HERE = Path(__file__).parent
DEFAULT_QUESTION = "What is the population of India plus the population of Japan?"


def main() -> None:
    load_dotenv(HERE / ".env")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument("--model", help="Override MODEL from .env for this run.")
    parser.add_argument("--max-steps", type=int, default=8, help="Maximum number of model calls.")
    args = parser.parse_args()

    tools = available_tools()
    print(f"Tools: {', '.join(tools)}")
    if "web_search" not in tools:
        print("⚠️  SERPER_API_KEY not set: running without web search.")

    agent = Agent(build_llm(args.model), system=build_system_prompt(tools))
    print(f"Question: {args.question}")
    answer = react_loop(agent, args.question, tools, max_steps=args.max_steps)
    print(f"\n✅ Final answer: {answer}")


if __name__ == "__main__":
    main()
