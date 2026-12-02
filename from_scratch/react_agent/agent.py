"""
The smallest possible agent: an LLM plus the list of messages exchanged so far.

An LLM API is stateless: every call must carry the whole conversation. The
`Agent` class keeps that list for us. Each call to `complete()` appends the new
user message, sends everything to the model, appends the reply and returns it.
This growing list is the agent's short-term memory, and it is also what lets a
ReAct loop work: every Thought, Action and Observation stays in the context,
so the model always knows what it has already done.
"""

from llm import LLM


class Agent:
    def __init__(self, llm: LLM, system: str = ""):
        self.llm = llm
        self.messages: list[dict] = []
        if system:
            self.messages.append({"role": "system", "content": system})

    def complete(self, message: str = "", stop: list[str] | None = None) -> str:
        """Send `message` (if any) plus the whole history, store the reply and return it."""
        if message:
            self.messages.append({"role": "user", "content": message})
        reply = self.llm.chat(self.messages, stop=stop).strip()
        self.messages.append({"role": "assistant", "content": reply})
        return reply
