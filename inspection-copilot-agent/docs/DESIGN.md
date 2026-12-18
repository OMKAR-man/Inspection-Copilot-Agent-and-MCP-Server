# Design decisions

**Why write the agent loop by hand?** It keeps the control flow explicit and testable (steps, retries, limits) and
avoids framework lock-in. Frameworks such as LangGraph add persistence and branching, which would be the next step.

**Why a JSON text protocol instead of native function calling?** It works with any chat model, including local ones.
The trade-off is less reliable structured output, which is why the loop validates and retries.

**Why a tool registry with validation?** The model is an untrusted caller. Validation, an allowlist, read-only
tools and parameterised SQL limit what a wrong or manipulated model output can do.

**Why deterministic grading?** Business rules must be auditable and repeatable. The LLM explains results; it does not decide them.

**Why reuse the registry for MCP?** One implementation, two interfaces (built-in agent and MCP clients), so behaviour cannot drift.

**Why ScriptedLLM in tests?** Agent logic can be tested deterministically and offline: happy path, invalid JSON,
tool errors, unknown tools, and step limits.

**Known weaknesses.** No auth on HTTP transports, no conversation memory, no tracing, synthetic data only,
Docker image not scanned for vulnerabilities.
