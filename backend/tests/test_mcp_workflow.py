"""Protocol boundary, verification, failure handling and report regression tests."""

import asyncio
from unittest.mock import Mock
import json

import pytest
import requests
from mcp import ClientSession, StdioServerParameters, stdio_client
import sys

from backend.mcp.client import MCPClient, REQUIRED, WorkflowError
from backend.models.workflow import Explanation
from backend.services.analysis import analyze
from backend.services.patch_engine import apply_single, apply_bulk
from mcp_server.ai_provider import OllamaProvider, AIUnavailable


def test_real_session_discovery_concurrency_and_recovery():
    async def run():
        client = MCPClient()
        try:
            rules, parsed = await asyncio.gather(
                client.call("get_supported_rules"),
                client.call("parse_source", {"source_code": "int x;"}),
            )
            assert client.names == REQUIRED and client.protocol
            assert rules["supported_rules_count"] == 10 and parsed["declarations"] == 1
            await client.close()
            assert client.session is None
            assert (await client.call("get_supported_rules")) == rules
            with pytest.raises(WorkflowError) as error:
                await client.call("parse_source", {"source_code": []})
            assert error.value.status == 422
        finally:
            await client.close()
        missing = MCPClient(command="missing-misra-interpreter.exe")
        with pytest.raises(WorkflowError):
            await missing.connect()
        await missing.close()

    asyncio.run(run())


def test_all_tools_over_stdio():
    # Only Ollama is replaced in this child. All transport, tool validation, rules,
    # source changes and receipts execute normally.
    setup = """
import asyncio
from mcp_server import server
from backend.models import workflow as w
def generate(messages, schema=None, validate=None):
    if schema is w.EvidenceChoice: return schema(index=0)
    if schema is w.ChatReply: return schema(answer="The source uses octal.")
    if schema is w.Explanation:
        return schema(**{k:(["Check the token"] if k in ("alternative_fixes","verification_steps") else "Review octal literal 077") for k in schema.model_fields})
    if schema is w.AdvisoryReview:
        return schema(feedback="Compare values",risks=[],verification_steps=["Re-analyze"])
    return "The source uses octal."
server.provider.generate_chat=generate
server.provider.status=lambda:(True,True,None)
asyncio.run(server.run_stdio_server())
"""

    async def run():
        async with (
            stdio_client(
                StdioServerParameters(
                    command=sys.executable, args=["-X", "utf8", "-c", setup]
                )
            ) as streams,
            ClientSession(*streams) as session,
        ):
            await session.initialize()
            tools = await session.list_tools()
            assert {t.name for t in tools.tools} == REQUIRED
            assert all(
                t.input_schema and t.output_schema and t.description
                for t in tools.tools
            )
            called = set()

            async def call(tool_name, **args):
                called.add(tool_name)
                response = await session.call_tool(tool_name, args)
                assert not response.is_error, response.content
                assert isinstance(response.structured_content, dict)
                return response.structured_content

            source = "int main(void){return 077;}\n"
            file = "sample.c"
            await call("get_supported_rules")
            await call("parse_source", source_code=source)
            scan = await call("analyze_source", source_code=source, file_name=file)
            (v,) = scan["violations"]
            context = {"source_code": source, "violation": v}
            ai = await call("explain_violation", **context)
            await call(
                "answer_code_question", source_code=source, question="Which literal?"
            )
            pp = await call("preview_patch", decision="Accept", **context)
            await call(
                "review_patch",
                original_code=source,
                patched_code=pp["modified_code"],
                rule_number="7.1",
            )
            applied = await call("apply_patch", decision="Accept", **context)
            candidate = applied["modified_code"]
            assert candidate == pp["modified_code"] == source.replace("077", "63")
            assert (
                applied["analysis"]["analysis_complete"]
                and not applied["analysis"]["violations"]
            )
            bulk = await call(
                "apply_bulk_patches", source_code=source, violations=[v, v]
            )
            assert bulk["ops_applied"] == 1 and bulk["ops_skipped_already_applied"] == 1
            verified = await call(
                "verify_source",
                original_code=source,
                source_code=candidate,
                file_name=file,
                lineage=applied["receipt"],
            )
            assert verified["verified"] and not verified["introduced"]
            assert (await call("get_agent_status"))["static_analyzer_available"]
            assert ai["finding"] and ai["fix"]
            assert "generate_compliance_report" not in called
            assert called == REQUIRED

    asyncio.run(run())


@pytest.mark.parametrize(
    "bad", ["", "nonsense", '{"misra_summary":"only"}', '{"what_ai_found": 3}']
)
def test_bounded_model_validation(monkeypatch, bad):
    response = Mock()
    response.json.return_value = {"message": {"content": bad}}
    post = Mock(return_value=response)
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(AIUnavailable):
        OllamaProvider().generate_chat([], Explanation)
    assert post.call_count == 2


def test_model_discovery_offline_timeout_and_valid_response(monkeypatch):
    provider = OllamaProvider()
    response = Mock()
    response.json.return_value = {"models": []}
    monkeypatch.setattr(requests, "get", Mock(return_value=response))
    assert provider.status()[:2] == (True, False)
    monkeypatch.setattr(requests, "get", Mock(side_effect=requests.ConnectionError()))
    assert provider.status()[:2] == (False, False)
    monkeypatch.setattr(requests, "post", Mock(side_effect=requests.Timeout()))
    with pytest.raises(AIUnavailable):
        provider.generate_chat([], Explanation)
    fields = {
        k: (
            ["Reparse"]
            if k in ("alternative_fixes", "verification_steps")
            else "Inspect octal 077"
        )
        for k in Explanation.model_fields
    }
    response.json.return_value = {"message": {"content": json.dumps(fields)}}
    monkeypatch.setattr(requests, "post", Mock(return_value=response))
    assert provider.generate_chat([], Explanation).model_dump() == fields


def test_parser_coordinates_and_unsupported_directives():
    source = '#define MASK 077\r\n/* long\r\n comment */ const char *url="http://a/*b*/";\r\nint main(void){ /* note */ return MASK; }\r\n'
    result = analyze(source, "coords.c")
    assert result.analysis_complete
    v = next(v for v in result.violations if v.rule_number == "7.1")
    assert (v.line, v.column) == (4, source.splitlines()[3].index("MASK") + 1)
    assert not v.patch_preview.can_autopatch
    for unsupported in [
        "#if FLAG\nint x;\n#endif",
        '#include "board.h"',
        "int f( {",
        "/* unterminated",
        "",
    ]:
        result = analyze(unsupported, "invalid.c")
        assert not result.analysis_complete and result.error


def test_advisory_retries_incorrect_c_rule_and_changed_tokens(monkeypatch):
    from mcp_server import server
    from backend.models.workflow import ChatInput, ReviewInput

    source = "int main(void){return 077;}"
    findings = analyze(source, "sample.c").violations
    bad_review = {
        "feedback": "Changed 77 to 63.",
        "risks": [],
        "verification_steps": ["Compare constants."],
    }
    good_review = {
        **bad_review,
        "feedback": "Changed 077 to 63, preserving the integer value.",
    }
    replies = iter(
        [
            "An incomplete reply",
            "C reads 077 in base eight, yielding 63.",
            json.dumps(bad_review),
            json.dumps(good_review),
        ]
    )

    def post(*args, **kwargs):
        response = Mock()
        response.json.return_value = {"message": {"content": next(replies)}}
        return response

    monkeypatch.setattr(requests, "post", post)
    answer = server.answer_code_question(
        ChatInput(question="What value?", source_code=source, violations=findings)
    )
    assert "base eight" in answer["answer"]
    review = server.review_patch(
        ReviewInput(
            original_code=source,
            patched_code=source.replace("077", "63"),
            rule_number="7.1",
        )
    )
    assert review.feedback == good_review["feedback"]


def test_individual_rule_failure_is_visible(monkeypatch):
    from backend.rules import ALL_RULES

    monkeypatch.setattr(
        ALL_RULES[1], "analyze", Mock(side_effect=RuntimeError("fixture failure"))
    )
    scan = analyze("int main(void){return 077;}", "a.c")
    assert scan.parse_valid and not scan.analysis_complete
    assert (
        scan.rule_failures == {"2.7": "fixture failure"}
        and len(scan.rules_executed) == 9
    )


def test_stale_tampered_invalid_manual_and_new_findings():
    source = "int main(void) { return 077; }"
    (v,) = analyze(source, "a.c").violations
    v.patch_preview.replacement_source = "untrusted client edit"
    assert apply_single(source, v).patched_source == source.replace("077", "63")
    for changed in ["\n" + source, source.replace("077", "076")]:
        out = apply_single(changed, v)
        assert not out.success and out.patched_source == changed
    for manual in ["int main(", source.replace("077", "066")]:
        out = apply_bulk(source, [v], manual)
        assert not out.success and out.patched_source == source and out.ops_applied == 0


def test_dead_expression_and_control_flow_boundaries():
    source = "int main(void){\nvolatile int port=0;\nport;\n123;\nreturn 0;\n124;\n}\n"
    dead = [v for v in analyze(source, "flow.c").violations if v.rule_number == "2.2"]
    assert [(v.line, v.column) for v in dead] == [(4, 1)]
    result = apply_single(source, dead[0])
    assert result.success and result.patched_source == source.replace("123;", "")


def test_manual_compiler_failure_rolls_back(monkeypatch):
    import subprocess
    import backend.services.analysis as services

    monkeypatch.setattr(services.shutil, "which", lambda _: "clang")
    monkeypatch.setattr(
        services.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(
            [], 1, b"", b"undeclared identifier"
        ),
    )
    source = "int main(void){return 077;}"
    (v,) = analyze(source, "f.c").violations
    result = apply_bulk(source, [v], source.replace("077", "missing"))
    assert result.parse_valid and not result.success
    assert result.patched_source == source and "undeclared" in result.error


def test_demo_sources_and_external_reference_guard():
    from pathlib import Path
    from mcp_server import server

    for file in (Path(__file__).resolve().parents[2] / "perf_test").glob("*.c"):
        source = file.read_text()
        baseline = analyze(source, file.name)
        result = apply_bulk(source, baseline.violations)
        assert (
            baseline.analysis_complete
            and result.success
            and not result.analysis.violations
        )
        if file.name == "small.c":
            assert len(baseline.violations) == result.ops_applied == 10
            guarded = server.application(
                source, baseline.violations, external_symbols=["sensor_global_status"]
            )
            assert guarded.success and [
                v.rule_number for v in guarded.analysis.violations
            ] == ["8.7"]


def test_identical_sibling_survives_with_its_own_id(monkeypatch):
    from mcp_server import server
    from backend.models.violation import PatchRequest

    source = "int main(void){return 077 + 077;}"
    first, second = analyze(source, "two.c").violations
    assert first.stable_id != second.stable_id
    result = server.apply_patch(
        PatchRequest(source_code=source, violation=first, decision="Accept")
    )
    assert result.success and result.applied_ids == [first.stable_id]
    (remaining,) = result.analysis.violations
    assert remaining.stable_id == second.stable_id
    again = server.apply_patch(
        PatchRequest(
            source_code=result.modified_code,
            violation=remaining,
            lineage=result.receipt,
            decision="Accept",
        )
    )
    assert again.success and again.applied_ids == [second.stable_id]
