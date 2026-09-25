# Manual Spans Cookbook

Reference for OTel Python API patterns. Use this for Strategy B (no auto-instrumentor)
or to supplement auto-instrumented spans.

Source: https://opentelemetry.io/docs/languages/python/instrumentation/
        https://opentelemetry.io/docs/languages/python/cookbook/

## Setup (minimal)

```python
pip install opentelemetry-api opentelemetry-sdk
```

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("my.service")
```

## Create a span

```python
with tracer.start_as_current_span("my-step") as span:
    span.set_attribute("input", json.dumps(data))
    result = do_work()
    span.set_attribute("output", json.dumps(result))
```

## Get and enrich the current span (without creating a new one)

Useful when inside a function called by an already-instrumented framework.

```python
from opentelemetry import trace

current_span = trace.get_current_span()
current_span.set_attribute("custom.key", "value")
```

## Nested spans

```python
with tracer.start_as_current_span("parent") as parent:
    parent.set_attribute("input", ...)
    with tracer.start_as_current_span("child") as child:
        child.set_attribute("input", ...)
        result = do_nested_work()
        child.set_attribute("output", ...)
    parent.set_attribute("output", ...)
```

## Decorator form

Useful for simple functions. Access the current span to set attributes.

```python
@tracer.start_as_current_span("classify")
def classify(query: str) -> str:
    current = trace.get_current_span()
    current.set_attribute("input", query)
    result = run_classifier(query)
    current.set_attribute("output", result)
    return result
```

## Record exceptions

```python
from opentelemetry.trace import Status, StatusCode

with tracer.start_as_current_span("risky-step") as span:
    try:
        result = do_risky_work()
        span.set_attribute("output", result)
    except Exception as e:
        span.set_status(Status(StatusCode.ERROR))
        span.record_exception(e)
        raise
```

## Context propagation across async tasks

When using asyncio.create_task, context is copied at creation time but not dynamically updated.
Re-attach the parent context explicitly if a child task needs to be nested under the parent span.

```python
import opentelemetry.context as otel_context

ctx = otel_context.get_current()  # capture before spawning
token = otel_context.attach(ctx)
try:
    result = await some_sdk_call()
finally:
    otel_context.detach(token)
```

## Manually setting span context (cross-service propagation)

```python
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

# Inject (sending side)
carrier = {}
TraceContextTextMapPropagator().inject(carrier)
# carrier now has {"traceparent": "..."}

# Extract (receiving side)
ctx = TraceContextTextMapPropagator().extract(carrier=carrier)
with tracer.start_as_current_span("child", context=ctx) as span:
    ...
```

## Span events (lightweight log points within a span)

```python
span.add_event("Retrieved user profile", {"user_id": user_id})
span.add_event("Cache miss")
```

## Semantic conventions for GenAI

Standard attribute keys (from opentelemetry-semantic-conventions package):
```
pip install opentelemetry-semantic-conventions
```

```python
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes

span.set_attribute(gen_ai_attributes.GEN_AI_SYSTEM, "openai")
span.set_attribute(gen_ai_attributes.GEN_AI_REQUEST_MODEL, "gpt-4o")
span.set_attribute(gen_ai_attributes.GEN_AI_USAGE_INPUT_TOKENS, 512)
span.set_attribute(gen_ai_attributes.GEN_AI_USAGE_OUTPUT_TOKENS, 128)
```

Raw string equivalents (if not using the package):
- `gen_ai.system` — provider name (openai, anthropic, etc.)
- `gen_ai.request.model` — model identifier
- `gen_ai.usage.input_tokens`
- `gen_ai.usage.output_tokens`
- `gen_ai.operation.name` — "chat", "embeddings", etc.
