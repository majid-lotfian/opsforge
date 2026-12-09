"""Opt-in operational telemetry; controlled synthetic evaluation content."""
import os
import json

def configure():
    if not os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING"):
        return
    from azure.monitor.opentelemetry import configure_azure_monitor
    configure_azure_monitor(
        logger_name="opsforge.telemetry",
        instrumentation_options={
            "fastapi": {"enabled": True},
            "requests": {"enabled": False},
            "urllib": {"enabled": False},
            "urllib3": {"enabled": False},
        },
    )

def record_result(result):
    from opentelemetry import trace
    span = trace.get_current_span()
    for key in ("variant", "retrieval_method", "review_status", "vector_status"):
        value = result.get(key)
        if isinstance(value, str):
            span.set_attribute("opsforge." + key, value)
    for key in ("retrieval_ms", "total_ms", "chat_input_tokens",
                "chat_output_tokens", "embedding_tokens", "search_ms",
                "comments_ms", "evidence_selection_calls", "comments_loaded"):
        value = result.get("metrics", {}).get(key)
        if type(value) in (int, float):
            span.set_attribute("opsforge." + key, value)
    span.set_attribute("opsforge.request_id", result["request_id"])
    for source, target in (("chat_input_tokens", "gen_ai.usage.input_tokens"),
                           ("chat_output_tokens", "gen_ai.usage.output_tokens")):
        value = result.get("metrics", {}).get(source)
        if type(value) is int:
            span.set_attribute(target, value)


def agent_span():
    from opentelemetry import trace
    return trace.get_tracer("opsforge.agent").start_as_current_span(
        "invoke_agent opsforge",
        attributes={
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.id": "opsforge",
            "gen_ai.agent.name": "opsforge",
        },
        record_exception=False,
        set_status_on_exception=False,
    )


def evaluation_messages(title, description, result):
    answer = {k: result.get(k) for k in ("summary", "likely_causes",
              "recommended_steps", "confidence", "missing_information")}
    def message(role, content):
        return json.dumps([{"role": role, "parts": [{"type": "text",
                           "content": content}]}], ensure_ascii=False)
    return (message("user", title + "\n" + description),
            message("assistant", json.dumps(answer, ensure_ascii=False)))

def record_evaluation_content(title, description, result):
    from opentelemetry import trace
    span = trace.get_current_span()
    inputs, outputs = evaluation_messages(title, description, result)
    span.set_attribute("gen_ai.input.messages", inputs)
    span.set_attribute("gen_ai.output.messages", outputs)
    span.set_attribute("opsforge.evaluation_capture", "synthetic")
