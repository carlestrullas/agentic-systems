"""
The tools the ReAct agent can use.

A tool is a plain Python function. To expose it to the model we also need a
name and a description, which go into the system prompt (see `react.py`).
The model never runs anything itself: it only writes the name of a tool and
its arguments, and our code calls the function and sends back the result.

* ``calculate``          evaluates arithmetic safely (no `eval`).
* ``lookup_population``  a fake database lookup with fixed numbers.
* ``web_search``         Google results through serper.dev; only registered
                         when SERPER_API_KEY is set.
"""

import ast
import json
import operator
import os
import urllib.request
from dataclasses import dataclass
from typing import Callable

from llm import is_set

# ── calculate ────────────────────────────────────────────────────────────────

_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _evaluate(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("exponent too large")
        return _OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_evaluate(node.operand))
    raise ValueError("only numbers and + - * / // % ** are allowed")


def calculate(expression: str) -> str:
    """Evaluate an arithmetic expression. Parsing it ourselves means the model can't run arbitrary code."""
    expression = expression.replace(",", "").replace("_", "")
    result = _evaluate(ast.parse(expression, mode="eval").body)
    return f"{result:,}" if isinstance(result, int) else f"{result:,.4f}".rstrip("0").rstrip(".")


# ── lookup_population ────────────────────────────────────────────────────────

POPULATIONS = {
    "india": 1_400_000_000,
    "china": 1_400_000_000,
    "united states": 330_000_000,
    "indonesia": 270_000_000,
    "brazil": 210_000_000,
    "russia": 145_000_000,
    "mexico": 126_000_000,
    "japan": 125_000_000,
    "united kingdom": 67_000_000,
    "spain": 48_000_000,
}


def lookup_population(country: str) -> str:
    """Return the population of a country from a small fixed table."""
    population = POPULATIONS.get(country.strip().lower())
    if population is None:
        known = ", ".join(name.title() for name in POPULATIONS)
        return f"Country not found. Known countries: {known}."
    return f"{population:,}"


# ── web_search ───────────────────────────────────────────────────────────────


def web_search(query: str, num_results: int = 5) -> str:
    """Search Google through the serper.dev API and return titles, dates and snippets."""
    request = urllib.request.Request(
        "https://google.serper.dev/search",
        data=json.dumps({"q": query, "num": num_results}).encode(),
        headers={"X-API-KEY": os.environ["SERPER_API_KEY"], "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        results = json.load(response).get("organic", [])
    if not results:
        return "No results."
    lines = []
    for r in results[:num_results]:
        date = f" ({r['date']})" if r.get("date") else ""
        lines.append(f"- {r.get('title', '')}{date}: {r.get('snippet', '')} [{r.get('link', '')}]")
    return "\n".join(lines)


# ── registry ─────────────────────────────────────────────────────────────────


@dataclass
class Tool:
    name: str
    function: Callable[..., str]
    arguments: str  # shown to the model, e.g. '{"expression": str}'
    description: str


def available_tools() -> dict[str, Tool]:
    tools = [
        Tool("calculate", calculate, '{"expression": str}',
             "Evaluates an arithmetic expression, e.g. (14 * 5) / 4. Use it for every calculation."),
        Tool("lookup_population", lookup_population, '{"country": str}',
             "Returns the population of a country, e.g. Japan."),
    ]
    if is_set("SERPER_API_KEY"):
        tools.append(Tool("web_search", web_search, '{"query": str}',
                          "Searches the web and returns the top results with their dates. "
                          "Use it for recent news or anything the other tools can't answer."))
    return {t.name: t for t in tools}
