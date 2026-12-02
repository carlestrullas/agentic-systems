# ReAct Agent

A ReAct (**Re**ason + **Act**) agent written in plain Python: no agent framework, only an LLM call, a list of messages, a prompt, a parser and a loop. This is the pattern CrewAI agents follow under the hood (compare with [`crew_ai/researcher_agent`](../../crew_ai/researcher_agent/)).

```
question ──▶ LLM: Thought + Action ──stop──▶ our code runs the tool ──▶ Observation ──┐
                 ▲                                                                    │
                 └──────────────────────── added to the messages ◀────────────────────┘
             ... until the LLM writes "Final Answer:"
```

## How it works

An LLM can only produce text. ReAct makes it act by giving it a strict format to write in, and by letting our code do what it asks:

```
Thought: I need the population of India first.
Action: lookup_population
Action Input: {"country": "India"}
Observation: 1,400,000,000          ◀── written by our code, not the model
Thought: Now I need Japan.
...
Thought: I now know the final answer
Final Answer: 1,525,000,000
```

| File | Role |
|---|---|
| [`agent.py`](agent.py) | `Agent`: the LLM plus the list of messages. Each `complete()` adds the new message, sends the whole history and stores the reply. This history is how the model remembers its earlier thoughts and observations. |
| [`tools.py`](tools.py) | The tools as plain functions, each with a name, its arguments and a description: `calculate` (safe arithmetic, parsed with `ast` instead of `eval`), `lookup_population` (a fixed table) and `web_search` (serper.dev, only when `SERPER_API_KEY` is set). |
| [`react.py`](react.py) | The ReAct logic. `build_system_prompt()` lists the tools and the required format. `parse_reply()` finds an `Action` + JSON `Action Input`, or a `Final Answer`. `run_tool()` calls the function. `react_loop()` repeats until a final answer or `max_steps`. |
| [`llm.py`](llm.py) | Model selection through [LiteLLM](https://github.com/BerriAI/litellm), the same `completion()` call for Ollama, OpenAI, Anthropic, Gemini or Groq. |

Some details that make the loop robust:

- **`stop=["Observation:"]`**: the model must stop right after writing an action. Without it, models often invent the observation themselves and answer from a made-up number.
- **Errors go back to the model**: an unknown tool, wrong arguments, a tool failure or a reply in the wrong format all become an `Observation: Error: ...`, so the model can correct itself instead of the program crashing.
- **An action wins over a final answer**: if a reply contains both, the action runs and the rest is ignored, because anything after the action was not based on a real result.
- **`max_steps`** stops a model that keeps looping.

The scripts build up the idea in three steps:

| Script | What it shows |
|---|---|
| [`01_chat_memory.py`](01_chat_memory.py) | One LLM call, then the `Agent` class: a second question ("What was my last message?") only works because the history is sent again. |
| [`02_react_by_hand.py`](02_react_by_hand.py) | The ReAct loop with a pause before each tool call: you see the Thought and Action, press Enter, and watch the Observation go back to the model. |
| [`03_react_loop.py`](03_react_loop.py) | The same loop running on its own, with optional web search. |

## Setup

```bash
cd from_scratch/react_agent
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

**Model:** set `MODEL` in `.env` (default `ollama/llama3.1:8b`). See [Choosing the model](../README.md#choosing-the-model). The agent has to follow the text format exactly, so with Ollama use a 7–8B model or larger; smaller models often skip the format or invent observations.

**Web search (optional):** get a free key at [serper.dev](https://serper.dev) and set `SERPER_API_KEY` to add the `web_search` tool.

## Run

```bash
python 01_chat_memory.py

python 02_react_by_hand.py
python 02_react_by_hand.py --question "What is double the population of Japan?" --show-prompt

python 03_react_loop.py
python 03_react_loop.py --question "What is 15% of the population of Brazil?"
python 03_react_loop.py --question "What is the latest news on the Agent2Agent protocol?"   # needs SERPER_API_KEY
python 03_react_loop.py --model gpt-4o-mini --max-steps 10
```

Every step is printed: the model's raw reply, then the observation our code sends back.

## Ideas to extend it

- Use the provider's **native tool calling** (`tools=[...]` in `completion()`) instead of parsing text, and compare how reliable each approach is with a small local model.
- Add a **scratchpad limit**: when the history gets long, summarise the oldest steps to keep the prompt short.
- Build the news example as two ReAct agents: a *collector* that searches the web and a *reporter* that writes a headline from the collector's final answer.
- Add a tool that asks the **user** a question (`ask_human`), so the agent can request missing information.
- Log every run (question, steps, answer) to `output/` and count how often each model breaks the format.
