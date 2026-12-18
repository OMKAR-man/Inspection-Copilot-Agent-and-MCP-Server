"""The agent loop: a small, explicit tool-calling (ReAct-style) controller written from scratch.

Protocol: on every turn the model must reply with ONE JSON object, either
    {"tool": "<name>", "args": {...}}      -> run a tool, feed the result back
    {"final": "<answer to the user>"}      -> finish
Guardrails: tool allowlist, argument validation, bounded steps, recovery from malformed output and tool errors.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .llm import ChatLLM
from .tools import ToolError, ToolRegistry

SYSTEM_TEMPLATE = """You are an inspection assistant for smartphone cosmetic grading.
You can only learn facts by calling tools. Never guess grades, counts, or defects.

Tools:
{tools}

Reply with exactly ONE JSON object and nothing else:
- To call a tool: {{"tool": "<name>", "args": {{...}}}}
- To answer the user: {{"final": "<answer>"}}
Use tool results to answer. If a tool reports an error, correct your call or explain the problem to the user."""


@dataclass
class Step:
    kind: str  # "tool_call" | "tool_result" | "tool_error" | "invalid_output"
    detail: str


@dataclass
class AgentResult:
    answer: str
    completed: bool
    steps: list[Step] = field(default_factory=list)


def parse_action(text: str) -> dict:
    """Extract the first JSON object from the model output (tolerates code fences / surrounding prose)."""
    start = text.find("{")
    if start == -1:
        raise ValueError("no JSON object found")
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(obj, dict) or not ({"tool", "final"} & set(obj)):
        raise ValueError("JSON must contain 'tool' or 'final'")
    return obj


class Agent:
    def __init__(self, llm: ChatLLM, tools: ToolRegistry, max_steps: int = 6):
        self.llm, self.tools, self.max_steps = llm, tools, max_steps

    def run(self, question: str) -> AgentResult:
        messages = [
            {"role": "system", "content": SYSTEM_TEMPLATE.format(tools=self.tools.describe())},
            {"role": "user", "content": question},
        ]
        steps: list[Step] = []
        for _ in range(self.max_steps):
            reply = self.llm.chat(messages)
            messages.append({"role": "assistant", "content": reply})
            try:
                action = parse_action(reply)
            except (ValueError, json.JSONDecodeError) as exc:
                steps.append(Step("invalid_output", str(exc)))
                messages.append({"role": "user", "content": f"Invalid reply ({exc}). Reply with exactly one JSON object."})
                continue

            if "final" in action:
                return AgentResult(str(action["final"]), True, steps)

            name, args = action["tool"], action.get("args", {})
            steps.append(Step("tool_call", f"{name}({json.dumps(args, sort_keys=True)})"))
            try:
                result = self.tools.call(name, args)
                payload = json.dumps(result, default=str)
                steps.append(Step("tool_result", payload))
                messages.append({"role": "user", "content": f"Tool result: {payload}"})
            except ToolError as exc:
                steps.append(Step("tool_error", str(exc)))
                messages.append({"role": "user", "content": f"Tool error: {exc}"})

        return AgentResult("I could not finish within the step limit.", False, steps)
