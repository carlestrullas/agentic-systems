"""
Step 2: the ReAct loop with you in it.

The model reasons and asks for tools, but nothing runs until you press Enter.
This makes each part of the loop visible: the model writes a Thought and an
Action and stops; our code parses the action, runs the tool and sends the
result back as an Observation; the model continues from there.

Usage:
    python 02_react_by_hand.py
    python 02_react_by_hand.py --question "What is double the population of Japan?"
    python 02_react_by_hand.py --show-prompt       # print the system prompt first
"""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from agent import Agent
from llm import build_llm
from react import Step, build_system_prompt, react_loop
from tools import available_tools

HERE = Path(__file__).parent
DEFAULT_QUESTION = "What is the population of India plus the population of Japan?"


def pause(step: Step) -> None:
    print(f"\n   🛠  The model wants to call {step.action}({json.dumps(step.action_input)})")
    input("   Press Enter to run the tool and send the result back... ")


def main() -> None:
    load_dotenv(HERE / ".env")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument("--model", help="Override MODEL from .env for this run.")
    parser.add_argument("--show-prompt", action="store_true", help="Print the system prompt before starting.")
    args = parser.parse_args()

    tools = available_tools()
    system_prompt = build_system_prompt(tools)
    if args.show_prompt:
        print(f"── System prompt ──\n{system_prompt}")

    agent = Agent(build_llm(args.model), system=system_prompt)
    print(f"Question: {args.question}")
    answer = react_loop(agent, args.question, tools, before_action=pause)
    print(f"\n✅ Final answer: {answer}")


if __name__ == "__main__":
    main()
