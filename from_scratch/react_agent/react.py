"""
ReAct (Reason + Act) written by hand: the prompt, the parser and the loop.

ReAct is not something the model does on its own. It comes from three pieces
of ordinary code, the same ones agent frameworks such as CrewAI use under the
hood:

1. A **system prompt** that lists the tools and forces a fixed format:
   ``Thought`` -> ``Action`` + ``Action Input`` -> (we add the ``Observation``)
   ... and finally ``Final Answer``.
2. A **parser** that reads the model's reply and finds either a tool call or
   the final answer.
3. A **loop** that runs the tool, sends the result back as an ``Observation``
   and calls the model again, until it gives a final answer or runs out of steps.

The model is called with ``stop=["Observation:"]``: it must stop right after
writing an action, so it cannot invent the tool's result itself.
"""

import json
import re
from dataclasses import dataclass
from typing import Callable

from agent import Agent
from tools import Tool

STOP = ["Observation:"]

SYSTEM_PROMPT = """\
You are a helpful assistant that answers questions by reasoning step by step and using tools.

You ONLY have access to the following tools, and should NEVER make up tools that are not listed here:

{tool_list}

IMPORTANT: Use the following format in your response:

Thought: what you know so far and what you need to do next
Action: the tool to use, exactly one of [{tool_names}]
Action Input: the input to the tool, as a JSON object with "-wrapped keys and values

Then STOP and wait. You will receive the tool's result as:

Observation: the result of the action

You may repeat Thought / Action / Action Input / Observation as many times as you need,
one action at a time. Use a tool for every fact and every calculation; do not guess.
Once all necessary information is gathered, respond with:

Thought: I now know the final answer
Final Answer: the complete answer to the original question

Example:

Question: What is double the population of Japan?
Thought: I need the population of Japan first.
Action: lookup_population
Action Input: {{"country": "Japan"}}
Observation: 125,000,000
Thought: Now I need to multiply it by 2.
Action: calculate
Action Input: {{"expression": "125000000 * 2"}}
Observation: 250,000,000
Thought: I now know the final answer
Final Answer: Double the population of Japan is 250,000,000.
"""


def build_system_prompt(tools: dict[str, Tool]) -> str:
    tool_list = "\n".join(
        f"Tool Name: {t.name}\nTool Arguments: {t.arguments}\nTool Description: {t.description}\n"
        for t in tools.values()
    )
    return SYSTEM_PROMPT.format(tool_list=tool_list.strip(), tool_names=", ".join(tools))


# ── parsing ──────────────────────────────────────────────────────────────────


@dataclass
class Step:
    """What the model asked for in one reply."""

    thought: str = ""
    action: str | None = None          # tool name, if it called a tool
    action_input: dict | None = None
    final_answer: str | None = None
    error: str | None = None           # set when the reply doesn't follow the format


ACTION = re.compile(r"Action\s*:\s*([\w-]+)")
ACTION_INPUT = re.compile(r"Action\s*Input\s*:\s*(.*)", re.S)
THOUGHT = re.compile(r"Thought\s*:\s*(.*?)(?=\n\s*(?:Action|Final Answer)\s*:|\Z)", re.S)
FINAL = re.compile(r"Final\s*Answer\s*:\s*(.*)", re.S)


def parse_input(text: str, tool: Tool | None) -> dict:
    """Read the JSON object after 'Action Input:'. Small models sometimes write a bare value instead."""
    start = text.find("{")
    if start != -1:
        try:
            value, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            pass
    # Fallback: a bare value such as `Japan` or `"Japan"` for a tool with one argument.
    bare = text.strip().splitlines()[0].strip().strip('"') if text.strip() else ""
    if tool is not None and bare:
        first_arg = re.search(r'"(\w+)"', tool.arguments)
        if first_arg:
            return {first_arg.group(1): bare}
    raise ValueError("Action Input must be a JSON object, e.g. {\"country\": \"Japan\"}")


def parse_reply(reply: str, tools: dict[str, Tool]) -> Step:
    step = Step()
    if m := THOUGHT.search(reply):
        step.thought = m.group(1).strip()

    action = ACTION.search(reply)
    final = FINAL.search(reply)

    # An action takes priority: anything the model wrote after it was not based on a real observation.
    if action and (not final or action.start() < final.start()):
        step.action = action.group(1)
        raw_input = ACTION_INPUT.search(reply, action.end())
        if not raw_input:
            step.error = "Missing 'Action Input:' after 'Action:'."
            return step
        try:
            step.action_input = parse_input(raw_input.group(1), tools.get(step.action))
        except ValueError as e:
            step.error = str(e)
        return step

    if final:
        step.final_answer = final.group(1).strip()
        return step

    step.error = (
        "Your reply did not follow the format. Write either 'Action:' plus 'Action Input:', "
        "or 'Final Answer:'."
    )
    return step


# ── acting ───────────────────────────────────────────────────────────────────


def run_tool(step: Step, tools: dict[str, Tool]) -> str:
    """Run the requested tool and return the observation. Errors go back to the model, so it can retry."""
    tool = tools.get(step.action or "")
    if tool is None:
        return f"Error: there is no tool called '{step.action}'. Use one of: {', '.join(tools)}."
    try:
        return str(tool.function(**(step.action_input or {})))
    except TypeError as e:
        return f"Error: wrong arguments for {tool.name}. Expected {tool.arguments}. ({e})"
    except Exception as e:  # noqa: BLE001 - any tool failure is reported to the model
        return f"Error while running {tool.name}: {e}"


# ── the loop ─────────────────────────────────────────────────────────────────


def react_loop(
    agent: Agent,
    question: str,
    tools: dict[str, Tool],
    max_steps: int = 8,
    before_action: Callable[[Step], None] | None = None,
) -> str:
    """Thought -> Action -> Observation, repeated until a Final Answer or `max_steps` model calls.

    `before_action` is called before each tool runs (02_react_by_hand.py uses it to pause).
    """
    message = f"Question: {question}"

    for i in range(1, max_steps + 1):
        reply = agent.complete(message, stop=STOP)
        print(f"\n── Step {i} ── model reply ──\n{reply}")
        step = parse_reply(reply, tools)

        if step.final_answer is not None:
            return step.final_answer

        if step.error:
            observation = f"Error: {step.error}"
        else:
            if before_action:
                before_action(step)
            observation = run_tool(step, tools)

        print(f"── Step {i} ── our code ──\nObservation: {observation}")
        message = f"Observation: {observation}"

    return f"No final answer after {max_steps} steps."
