"""Interactive demo. Needs LLM_API_KEY. Example: python examples_demo.py "Grade DEV007 and explain why"."""
import sys

from agent.db import connect, seed
from agent.llm import build_llm
from agent.loop import Agent
from agent.tools import build_inspection_tools

conn = connect()
seed(conn)
agent = Agent(build_llm(), build_inspection_tools(conn))
result = agent.run(" ".join(sys.argv[1:]) or "Summarise batch B1 and name the worst-graded device in it.")
for step in result.steps:
    print(f"[{step.kind}] {step.detail}")
print("\nANSWER:", result.answer)
