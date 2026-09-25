# Backend Attribute Notes

Reference for known attribute names across observability backends.
Use these when adding a new entry to `ATTRIBUTE_MAP` in `tracing_utils.py`.

## Langfuse

Docs: https://langfuse.com/docs/opentelemetry

| Generic key | Langfuse attribute |
|---|---|
| `trace_name` | `langfuse.trace.name` |
| `trace_input` | `langfuse.trace.input` |
| `trace_output` | `langfuse.trace.output` |
| `trace_tags` | `langfuse.trace.tags` |
| `session_id` | `langfuse.session.id` |
| `user_id` | `langfuse.user.id` |
| `prompt_name` | `langfuse.observation.prompt.name` |
| `prompt_version` | `langfuse.observation.prompt.version` |
| `model_name` | `langfuse.observation.model.name` |
| `input` | `langfuse.observation.input` |
| `output` | `langfuse.observation.output` |

Span type is inferred by Langfuse from `openinference.span.kind` set by auto-instrumentors.

**Session/user grouping — use the exact keys above, nothing else.** `langfuse.session.id` and
`langfuse.user.id` are the only keys Langfuse's OTel ingestion reads for session/user grouping
(a bare `session.id` / `user.id`, without the `langfuse.` prefix, also works). A plausible-looking
alternative, `langfuse.trace.session_id`, was tried and confirmed **not** to work — traces ingest
with `sessionId=null` and never group. Do not reintroduce that pattern.

**`gen_ai.usage.input_tokens` / `gen_ai.usage.output_tokens` are Langfuse-supported directly** —
not just a generic OTel convention that happens to pass through. Langfuse accepts them as an
alternative to the `langfuse.observation.usage_details` JSON string.

**There is no `project` / `project_id` Langfuse attribute.** Langfuse project scoping comes from
the API key/host used to authenticate, not from a span or resource attribute. If an app wants a
custom "project" tag for its own filtering, it is inert to Langfuse and should NOT go through
`ATTRIBUTE_MAP` — it isn't backend-specific, every backend would just get an arbitrary custom key.
Set it as a plain resource attribute instead (e.g. `project.id`), the same way `SERVICE_NAME` is set.

## Galileo

Docs: https://docs.galileo.ai/galileo/observe/integrations/opentelemetry

Attribute names to be confirmed from Galileo docs — fill in when integrating.

## Arize / Phoenix

Docs: https://docs.arize.com/arize/llm-tracing/opentelemetry

Uses OpenInference semantic conventions directly.
Most attributes set by auto-instrumentors are already compatible.
Custom attributes use `arize.*` prefix — confirm from docs.

## OTel Semantic Conventions (universal)

These are standardized and should be the same across all backends:

| Generic key | OTel attribute |
|---|---|
| `input_tokens` | `gen_ai.usage.input_tokens` |
| `output_tokens` | `gen_ai.usage.output_tokens` |
| `model_name` (gen_ai) | `gen_ai.request.model` |

---

## Auto-instrumentor compatibility

`openinference.instrumentation.openai_agents` sets these on agent/LLM/tool spans automatically:
- `openinference.span.kind` → `AGENT`, `LLM`, `TOOL`
- `llm.system` → `openai`
- `llm.model_name`
- `llm.token_count.prompt`, `llm.token_count.completion`
- `input.mime_type`, `output.mime_type`

These do not need to be set manually. `ContextInjectingProcessor` adds `session_id` and `user_id` on top of these at span start.
