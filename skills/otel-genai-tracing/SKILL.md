---
name: otel-genai-tracing
description: >
  Use this skill whenever you need to add, fix, or redesign observability/tracing in a GenAI or
  agentic application. Triggers on: "add tracing", "set up observability", "switch backends",
  "spans have no input/output", "session_id not propagating", "make tracing backend-agnostic",
  "OpenTelemetry", "OTEL", "instrument my agent", "trace my LLM calls", "run evals on traces",
  "evaluate at module level", "which instrumentor should I use", or any request to instrument
  an AI application using OpenAI Agents, LangChain, Anthropic, or direct LLM calls.
  This skill starts by identifying the architecture, then selects the right instrumentor strategy,
  then covers how to add custom spans with mandatory input/output for eval readiness.
---

# OTel GenAI Tracing Skill

## Start Here: Identify the Architecture

Before writing a single line of tracing code, you must understand how the application is built.
The architecture determines which instrumentors to use and how much manual span work is needed.

Ask or determine:

1. **What is the entry point?** CLI, background worker, chat UI, custom service?
2. **What orchestrates the LLM calls?** Agent SDK, LangChain/LangGraph, direct client calls, custom code?
3. **Which LLM providers?** OpenAI, Anthropic, both, via a gateway?
4. **How many distinct logical steps exist?** Each step that needs eval coverage needs its own span.
5. **What backend is tracing sent to?** Langfuse, Galileo, Arize, etc.

The answers map directly to the instrumentor choices below. Pick only what the architecture needs.
Do not add instrumentors for libraries not in use.

---

## Two Instrumentation Strategies

### Strategy A — Auto-instrumentor first

Use when a library instrumentor exists for your framework/SDK. It handles baseline span creation.
You add custom spans on top for logical steps and the root.

Good for: OpenAI Agents SDK, LangChain.

### Strategy B — Manual instrumentation from the OTel API

Use when no suitable library instrumentor exists, or when you need precise control over every span.
You create all spans yourself using the core OTel Python API.

Good for: custom orchestration code, Anthropic-only apps with bespoke pipelines, anything not covered by an instrumentor.

Both strategies use the same `tracing_utils.py` and `tracing.py` files. The difference is what gets called in `tracing.py`.

---

## Available Instrumentors — Pick What Matches

### OpenAI Agents SDK (agent-based orchestration)
```
pip install opentelemetry-instrumentation-openai-agents-v2
```
```python
from opentelemetry.instrumentation.openai_agents import OpenAIAgentsInstrumentor
OpenAIAgentsInstrumentor().instrument(tracer_provider=provider)
```
Covers: agent steps, LLM calls within agent, tool calls. Input/output on LLM/tool spans is automatic.
Use when: the app uses `Runner.run_streamed`, `Runner.run`, or any OpenAI Agents SDK primitives.

---

### Direct OpenAI client calls (no agent SDK)
```
pip install opentelemetry-instrumentation-openai-v2
```
```python
from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor
OpenAIInstrumentor().instrument()
# OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true  ← enable prompt/completion capture
```
Covers: `client.chat.completions.create`, `client.embeddings.create`.
Use when: calling the OpenAI client directly, not via an agent SDK.
Note: official OTel project, follows GenAI semantic conventions. Different from `opentelemetry-instrumentation-openai` (Traceloop).

---

### Anthropic SDK
```
pip install opentelemetry-instrumentation-anthropic
```
```python
from opentelemetry.instrumentation.anthropic import AnthropicInstrumentor
AnthropicInstrumentor().instrument()
# TRACELOOP_TRACE_CONTENT=false  ← disable prompt/completion for privacy
```
Covers: `client.messages.create` calls.
Use when: using the Anthropic Python SDK directly.

---

### LangChain / LangGraph
```
pip install opentelemetry-instrumentation-langchain
```
```python
from opentelemetry.instrumentation.langchain import LangchainInstrumentor
LangchainInstrumentor().instrument()
```
Covers: chains, LLM calls, tool calls, retrievers.
Use when: the orchestration layer is LangChain or LangGraph.

---

### Manual / no instrumentor (Strategy B)
```
pip install opentelemetry-api opentelemetry-sdk
```
Use the OTel Python API directly. See the Manual Spans section below.
Use when: custom orchestration, Anthropic without the instrumentor, or when you need span-level precision not achievable via auto-instrumentation.

---

## Core Files

### `tracing.py` — provider setup and instrumentor registration

This is the only file that imports backend SDKs or activates instrumentors.

```python
from opentelemetry import trace as otel_trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from tracing_utils import ContextInjectingProcessor

# ── Backend exporter — swap this when switching backends ──────────────────────
from langfuse.opentelemetry import LangfuseSpanExporter
exporter = LangfuseSpanExporter()
# Galileo: from galileo.opentelemetry import GalileoSpanExporter

# ── Provider ──────────────────────────────────────────────────────────────────
provider = TracerProvider()
provider.add_span_processor(ContextInjectingProcessor())  # always first
provider.add_span_processor(BatchSpanProcessor(exporter))
otel_trace.set_tracer_provider(provider)

tracer = otel_trace.get_tracer("your-service-name")

# ── Instrumentors — activate only what the architecture uses ──────────────────

# OpenAI Agents SDK
# from opentelemetry.instrumentation.openai_agents import OpenAIAgentsInstrumentor
# OpenAIAgentsInstrumentor().instrument(tracer_provider=provider)

# Direct OpenAI client calls
# from opentelemetry.instrumentation.openai_v2 import OpenAIInstrumentor
# OpenAIInstrumentor().instrument()

# Anthropic SDK
# from opentelemetry.instrumentation.anthropic import AnthropicInstrumentor
# AnthropicInstrumentor().instrument()

# LangChain
# from opentelemetry.instrumentation.langchain import LangchainInstrumentor
# LangchainInstrumentor().instrument()
```

---

### `tracing_utils.py` — backend-agnostic helpers

```python
import os
import json
from contextvars import ContextVar
from opentelemetry.sdk.trace import SpanProcessor

# ── Request context ───────────────────────────────────────────────────────────
_session_id: ContextVar[str] = ContextVar("session_id", default="")
_user_id: ContextVar[str] = ContextVar("user_id", default="")

def set_request_context(session_id: str, user_id: str) -> None:
    """
    Call once per request, before any LLM/agent work.
    Populates context vars that ContextInjectingProcessor reads on every span.
    """
    _session_id.set(session_id or "")
    _user_id.set(user_id or "")


# ── Attribute map — add backends here, nowhere else ───────────────────────────
ATTRIBUTE_MAP: dict[str, dict[str, str]] = {
    "langfuse": {
        "trace_name":     "langfuse.trace.name",
        "trace_input":    "langfuse.trace.input",
        "trace_output":   "langfuse.trace.output",
        "trace_tags":     "langfuse.trace.tags",
        "prompt_name":    "langfuse.observation.prompt.name",
        "prompt_version": "langfuse.observation.prompt.version",
        "model_name":     "langfuse.observation.model.name",
        "input":          "langfuse.observation.input",
        "output":         "langfuse.observation.output",
        "session_id":     "langfuse.session.id",
        "user_id":        "langfuse.user.id",
        "input_tokens":   "gen_ai.usage.input_tokens",
        "output_tokens":  "gen_ai.usage.output_tokens",
    },
    "galileo": {
        "trace_name":     "galileo.trace.name",
        "trace_input":    "galileo.trace.input",
        "trace_output":   "galileo.trace.output",
        "trace_tags":     "galileo.trace.tags",
        "prompt_name":    "galileo.prompt.name",
        "prompt_version": "galileo.prompt.version",
        "model_name":     "galileo.model.name",
        "input":          "galileo.input",
        "output":         "galileo.output",
        "session_id":     "galileo.session.id",
        "user_id":        "galileo.user.id",
        "input_tokens":   "gen_ai.usage.input_tokens",
        "output_tokens":  "gen_ai.usage.output_tokens",
    },
}

_BACKEND = os.getenv("OBSERVABILITY_BACKEND", "langfuse")

def _get_mapping() -> dict[str, str]:
    return ATTRIBUTE_MAP.get(_BACKEND, ATTRIBUTE_MAP["langfuse"])


def set_span_attrs(span, **kwargs) -> None:
    """
    Set attributes using generic keys. session_id and user_id auto-injected.
    Always use this — never call span.set_attribute with backend-specific keys directly.
    """
    mapping = _get_mapping()
    kwargs.setdefault("session_id", _session_id.get())
    kwargs.setdefault("user_id", _user_id.get())
    for key, value in kwargs.items():
        if value is None:
            continue
        attr = mapping.get(key)
        if attr:
            if isinstance(value, (list, dict)):
                value = json.dumps(value)
            span.set_attribute(attr, str(value))


def set_trace_attrs(span, name: str, input: str = None,
                    output: str = None, tags: list = None) -> None:
    """Root span only. Call twice: input before work, output+name after."""
    set_span_attrs(span, trace_name=name, trace_input=input,
                   trace_output=output, trace_tags=tags)


class ContextInjectingProcessor(SpanProcessor):
    """
    Injects session_id and user_id into every span at start time —
    including auto-instrumented spans from library instrumentors.
    Must be registered before the export processor.
    """
    def on_start(self, span, parent_context=None):
        mapping = _get_mapping()
        if sid := _session_id.get():
            if attr := mapping.get("session_id"):
                span.set_attribute(attr, sid)
        if uid := _user_id.get():
            if attr := mapping.get("user_id"):
                span.set_attribute(attr, uid)

    def on_end(self, span): pass
    def shutdown(self): pass
    def force_flush(self, timeout_millis=30000): pass
```

---

## Manual Spans — How and When

### The root span

Wrap the entire request. Set input immediately, set output and name after work completes.
Name is set after because you often don't know which code path ran until it finishes.

```python
from tracing import tracer
from tracing_utils import set_request_context, set_trace_attrs

async def handle_request(message: str, session_id: str, user_id: str):
    with tracer.start_as_current_span("pending") as root_span:
        set_request_context(session_id=session_id, user_id=user_id)
        set_trace_attrs(root_span, name="pending", input=message)

        result = await run_pipeline(message)

        # Resolved after the fact
        name = "Coaching Session" if not intro_mode else "Introduction"
        set_trace_attrs(root_span, name=name, output=result)
        return result
```

---

### A module span (logical step)

Every distinct logical step that needs eval coverage gets a span. Input and output are mandatory.

```python
from tracing import tracer
from tracing_utils import set_span_attrs

async def entity_recognition(query: str, history: str) -> dict:
    with tracer.start_as_current_span("Entity Recognition") as span:
        # Input set immediately
        set_span_attrs(span,
            prompt_name="my-app/entity-recognition",
            prompt_version="3",
            model_name="gpt-4o",
            input=json.dumps({"query": query, "history": history}),
        )
        result = await call_llm(query, history)
        # Output set before span closes — always
        set_span_attrs(span, output=json.dumps(result))
        return result
```

---

### Wrapping an agent SDK call (when using OpenAI Agents + auto-instrumentor)

The auto-instrumentor creates child spans inside. Your wrapper adds the module-level input/output.

```python
async def run_master_agent(agent_input: str) -> MasterOutput:
    with tracer.start_as_current_span("Master Agent Execution") as span:
        set_span_attrs(span, input=agent_input)

        # Re-attach OTel context if the SDK uses asyncio.create_task internally
        import opentelemetry.context as otel_context
        ctx = otel_context.get_current()
        token = otel_context.attach(ctx)
        try:
            result = Runner.run_streamed(agent, agent_input)
            async for event in result.stream_events():
                ...
            final = result.final_output
        finally:
            otel_context.detach(token)

        set_span_attrs(span, output=str(final))
        return final
```

---

### Strategy B: pure manual span (no auto-instrumentor)

When no instrumentor is available, create all spans yourself using the OTel API directly.

```python
from opentelemetry import trace
from tracing_utils import set_span_attrs

async def call_claude(messages: list, model: str) -> str:
    tracer = trace.get_tracer("my-app")
    with tracer.start_as_current_span("Claude Generation") as span:
        set_span_attrs(span,
            model_name=model,
            input=json.dumps(messages),
        )
        response = await anthropic_client.messages.create(
            model=model, messages=messages, max_tokens=1024
        )
        output = response.content[0].text
        set_span_attrs(span,
            output=output,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
        return output
```

You can also use the decorator form for simpler functions:

```python
tracer = trace.get_tracer("my-app")

@tracer.start_as_current_span("My Step")
def my_step(data):
    current = trace.get_current_span()
    current.set_attribute("input", json.dumps(data))
    result = process(data)
    current.set_attribute("output", json.dumps(result))
    return result
```

---

## The Input/Output Rule

Every span at every level must have both `input` and `output` before it closes.
This is what makes evals possible at any granularity.

| Span | Input | Output | How |
|---|---|---|---|
| Root span | Raw user message | Final response | `set_trace_attrs`, called twice |
| Module span | Step arguments / prompt | Step result | `set_span_attrs`, set before return |
| LLM generation | Messages array | Completion text | Auto-instrumentor (if active) |
| Tool call | Tool args | Tool output | Auto-instrumentor (if active) |

If an auto-instrumentor is not capturing message content, set `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true` (openai-v2) or check the library's content capture env var.

---

## Architecture → Instrumentation Decision Table

| App structure | Entry point instrumentor | LLM instrumentor | Manual spans needed |
|---|---|---|---|
| OpenAI Agents SDK | None | OpenAIAgentsInstrumentor | Root span, module wrappers |
| Direct OpenAI calls | None | OpenAIInstrumentor (v2) | Module spans for each logical step |
| Anthropic SDK | None | AnthropicInstrumentor | Module spans for each logical step |
| LangChain / LangGraph | None | LangchainInstrumentor | Module spans for custom steps outside LangChain |
| CLI / background worker + any LLM | None | Pick from above | Root span wrapping the job, all module spans |
| Custom orchestration, no framework | None | None (Strategy B) | All spans manual using OTel API |
| Mix of agent + direct calls | None | Both OpenAIAgentsInstrumentor + OpenAIInstrumentor | Module wrappers around each segment |

---

## Common Problems and Fixes

**Auto-instrumented spans appear as separate root spans (depth 0, not nested)**
The SDK uses `asyncio.create_task` internally which breaks OTel context propagation.
Fix: call `tracer.start_as_current_span` before the SDK call. If still broken, re-attach context explicitly with `otel_context.attach(ctx)` before the SDK call and detach in `finally`.

**session_id / user_id missing from auto-instrumented spans**
Fix: `ContextInjectingProcessor` covers all spans. Register it before the export processor. Call `set_request_context` before any LLM or agent work begins.

**Root span output is empty**
Fix: `set_trace_attrs` is only called with input, not output. Call it again after the pipeline returns, passing the result and the resolved name.

**Root span name is wrong (hardcoded before the workflow ran)**
Fix: use a placeholder name at span creation. Update name + output after the pipeline completes.

**LLM calls not appearing in traces (Strategy A)**
Fix: confirm the right instrumentor is active for the library in use. `OpenAIAgentsInstrumentor` does not cover direct `client.chat.completions.create` calls — use `OpenAIInstrumentor` for those.

**Prompts and completions not visible in spans**
Fix: content capture is off by default. Set `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true` for openai-v2, or check the equivalent env var for the instrumentor in use.

**session_id / user_id set but traces still don't group in Langfuse's UI**
Fix: confirm the exported attribute key is exactly `langfuse.session.id` / `langfuse.user.id` (a `langfuse.trace.*`-prefixed variant silently ingests with `sessionId=null`). See `references/backend-notes.md` for the verified key names — check this before adding new keys to `ATTRIBUTE_MAP`.

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `OBSERVABILITY_BACKEND` | `langfuse` | Which attribute map `tracing_utils` uses |
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` | `false` | Enable prompt/completion capture (openai-v2) |
| `TRACELOOP_TRACE_CONTENT` | `true` | Set to `false` to disable capture (Anthropic, LangChain instrumentors) |

---

## What NOT to do

- Do not import backend SDKs anywhere except `tracing.py`
- Do not call `span.set_attribute("langfuse.observation.input", ...)` directly — always use `set_span_attrs`
- Do not activate instrumentors for libraries not in the app
- Do not skip `output` on any module span — missing output = span cannot be used for evals
- Do not set `session_id`/`user_id` on spans individually — `ContextInjectingProcessor` handles it
- Do not hardcode the root span name before the pipeline runs

---

## Adding a New Observability Backend

1. Add a new key to `ATTRIBUTE_MAP` in `tracing_utils.py` with that backend's attribute names
2. Swap the exporter import in `tracing.py`
3. Set `OBSERVABILITY_BACKEND=<backend>` in env
4. No changes to application or module code

See `references/backend-notes.md` for known attribute names per backend.
See `references/manual-spans-cookbook.md` for additional OTel Python patterns.