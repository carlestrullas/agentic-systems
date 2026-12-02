# From scratch

Agents built **without a framework**: only an LLM API and plain Python. Frameworks such as CrewAI hide the agent loop behind `Agent`, `Task` and `Crew`; here every piece is written by hand, so you can see what those classes actually do.

## Learning path

| # | Example | Agents | Introduces |
|---|---|---|---|
| 1 | [`react_agent`](react_agent/) | 1 | The ReAct pattern by hand: message history as memory, a system prompt with tools and a fixed format, parsing `Action` / `Action Input` / `Final Answer`, running tools and sending `Observation`s back, `stop` sequences and `max_steps`. |

## Choosing the model

Every example selects the LLM with one variable, `MODEL`, in its `.env` file, exactly as in the [CrewAI examples](../crew_ai/README.md#choosing-the-model). The model is called through [LiteLLM](https://github.com/BerriAI/litellm), so the same names work: a **local model with Ollama** (free, no API key) or a **hosted model with an API key**.

### Common setup

Each example is self-contained. From its folder:

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

### Option A: local model with Ollama (no API key)

```bash
ollama pull llama3.1:8b
ollama serve        # not needed if the Ollama desktop app is already open
```

```env
MODEL=ollama/llama3.1:8b
OLLAMA_BASE_URL=http://localhost:11434
```

A hand-written agent depends on the model following a text format exactly, so 7–8B models (`llama3.1:8b`, `qwen2.5:7b`) are the minimum; 1–3B models often break the format.

### Option B: hosted model with an API key

```env
MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-...
```

| Provider | `MODEL` example | Key variable |
|---|---|---|
| OpenAI | `gpt-4o-mini` | `OPENAI_API_KEY` |
| Anthropic | `anthropic/claude-sonnet-4-5` | `ANTHROPIC_API_KEY` |
| Google Gemini | `gemini/gemini-2.0-flash` | `GEMINI_API_KEY` |
| Groq | `groq/llama-3.3-70b-versatile` | `GROQ_API_KEY` |

### Switching model for one run

Every script accepts `--model`, which overrides `.env` for that run:

```bash
python 03_react_loop.py --model gpt-4o-mini
```

### How it works

Each example has a copy of the same [`llm.py`](react_agent/llm.py). `build_llm()` reads `MODEL`, checks that Ollama is running and the model is pulled (or that the provider's API key is set), and returns an `LLM` whose `chat(messages, stop=...)` calls `litellm.completion()` and returns the reply text. If something is missing, the script stops with a message that says what to do.

## Conventions

The same as in [`crew_ai`](../crew_ai/README.md#conventions): every example has a `README.md` (diagram, how it works, **Setup**, **Run**, **Ideas to extend it**), `requirements.txt`, `.env.example` with `REPLACE_ME` placeholders and a copy of `llm.py`, which is **identical in every example of this folder** (it is a different file from the CrewAI `llm.py`, because there is no CrewAI `LLM` class here). Generated files go in `output/`.

## Core concepts

| Concept | Built by hand |
|---|---|
| **Message history** | A list of `{"role", "content"}` dicts sent in full on every call; the LLM API itself remembers nothing. |
| **Tool** | A Python function plus a name, arguments and a description that go into the system prompt. The model only *names* the tool; our code runs it. |
| **ReAct** | A loop of `Thought` → `Action` + `Action Input` → `Observation`, ending with `Final Answer`. The format comes from the prompt, not from the model. |
| **Stop sequence** | `stop=["Observation:"]` ends the model's reply after an action, so it can't invent the result. |
| **Parser** | Regexes and `json` that turn the reply into a tool call or a final answer, and turn format mistakes into error observations the model can fix. |
