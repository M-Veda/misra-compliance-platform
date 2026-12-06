"""Stdio MCP server using the installed official Python SDK 2.0."""

import asyncio
import hashlib
import hmac
import json
import logging
import secrets
import os
import re

from mcp import types
from mcp.server import Server
from mcp.server.stdio import stdio_server
from pydantic import ValidationError

from backend.models import workflow as w
from backend.models.violation import AnalysisResult, PatchRequest
from backend.services.analysis import analyze, compare, check_syntax
from backend.services import patch_engine
from backend.services.parser import CParserService
from backend.rules import ALL_RULES
from mcp_server.ai_provider import OllamaProvider, AIUnavailable
from mcp_server.prompt_manager import prompt_manager

logger = logging.getLogger(__name__)
provider = OllamaProvider()
registry = {}
receipt_key = bytes.fromhex(
    os.environ.get("MISRA_RECEIPT_KEY") or secrets.token_hex(32)
)


def tool(arguments, output):
    def register(func):
        registry[func.__name__] = (arguments, output, func)
        return func

    return register


@tool(w.Arguments, w.RulesResult)
def get_supported_rules(args):
    """List metadata from the installed deterministic rule registry."""
    return {
        "supported_rules_count": len(ALL_RULES),
        "rules": [
            {key: getattr(rule, key) for key in w.RuleInfo.model_fields}
            for rule in ALL_RULES
        ],
    }


@tool(w.SourceInput, w.ParseResult)
def parse_source(args):
    """Parse one C translation unit and count original top-level declarations."""
    ast, error = CParserService.parse_code(args.source_code, args.file_name)
    return {
        "parse_valid": ast is not None,
        "declarations": len(ast.ext) if ast else 0,
        "error": error,
    }


@tool(w.AnalyzeInput, AnalysisResult)
def analyze_source(args):
    """Parse the original source, run all registered visitors and build source-bound previews."""
    return analyze(args.source_code, args.file_name, args.config.include_patch_previews)


@tool(w.VerificationInput, w.VerificationResult)
def verify_source(args):
    """Reparse baseline and working source and compare the executed checks and findings."""
    baseline = analyze(args.original_code, args.file_name, False)
    final = analyze(args.source_code, args.file_name)
    check_syntax(final)
    restore_ids(final, args.lineage)
    return w.VerificationResult(
        baseline=baseline,
        final=final,
        introduced=compare(baseline, final),
        verified=baseline.analysis_complete and final.analysis_complete,
    )


def current_finding(args):
    v = args.violation
    scan = analyze(args.source_code, v.file)
    restore_ids(scan, args.lineage)
    for finding in scan.violations:
        if (finding.stable_id, finding.source_digest, finding.line, finding.column) == (
            v.stable_id,
            v.source_digest,
            v.line,
            v.column,
        ):
            return finding
    raise ValueError("Finding or preview is stale. Analyze the current source again.")


def messages(prompt, system):
    return [{"role": "system", "content": system}, {"role": "user", "content": prompt}]


def select_evidence(question, options):
    """Let the local model choose a supported statement without inventing a new one."""
    choices = "\n".join(f"{i}. {item}" for i, item in enumerate(options))

    def validate(choice):
        if choice.index >= len(options):
            raise ValueError("Choose an index in the supplied list.")

    choice = provider.generate_chat(
        messages(
            question + "\n" + choices,
            "Select the most relevant evidence for the question. Return its zero-based index.",
        ),
        w.EvidenceChoice,
        validate=validate,
    )
    return options[choice.index]


@tool(w.EvidenceInput, w.Explanation)
def explain_violation(args):
    """Select a brief, source-supported explanation and present the exact proposed remedy."""
    v = current_finding(args)
    options = [v.message]
    if v.reason and len(v.reason) <= 340 and v.reason != v.message:
        options.append(v.reason)
    if v.rule_number == "2.2" and v.ast_evidence:
        options = [
            f"The statement {v.ast_evidence[:160]}; computes a value that is discarded and has no observed side effects."
        ]
    if v.rule_number == "7.1" and re.fullmatch(r"0[0-7]+[uUlL]*", v.ast_evidence):
        options.append(octal_value_evidence(v.ast_evidence))
    detail = select_evidence(
        f"Which observation best explains rule {v.rule_number} at line {v.line} to a developer?",
        options,
    )
    return w.Explanation(finding=detail, fix=v.patch_preview.explanation)


def octal_value_evidence(token):
    digits = token.rstrip("uUlL")
    value = int(digits, 8)
    arithmetic = ""
    if len(digits) == 3:
        arithmetic = f" ({int(digits[1])} * 8) + {int(digits[2])} = {value}."
    return f"{token} is written in base 8.{arithmetic} Its decimal integer value is {value}."


def check_literal_bases(text, old, new):
    for spelling, wrong_base in ((old, "10|ten"), (new, "8|eight")):
        if re.search(
            rf"\b{re.escape(spelling)}\b[`'\"]?,?\s+(?:which\s+)?(?:is\s+)?(?:written\s+|expressed\s+)?in base (?:{wrong_base})\b",
            text,
            re.I,
        ):
            raise ValueError(
                f"The source literal {old} is octal and the replacement {new} is decimal."
            )


@tool(w.ChatInput, w.Answer)
def answer_code_question(args):
    """Answer a developer question using the supplied C source and detector diagnostics."""
    from .code_context import answer_question

    return {"answer": answer_question(args, provider, select_evidence)}


@tool(w.ReviewInput, w.AdvisoryReview)
def review_patch(args):
    """Provide advisory TinyLlama feedback about a proposed change without authorizing application."""
    from difflib import unified_diff

    changes = list(
        unified_diff(
            args.original_code.splitlines(),
            args.patched_code.splitlines(),
            n=0,
        )
    )[2:]
    removed = "\n".join(line[1:] for line in changes if line.startswith("-"))
    added = "\n".join(line[1:] for line in changes if line.startswith("+"))
    if not removed and not added:
        raise ValueError("The proposed edit has no changed C lines to review.")
    prompt = prompt_manager.build_patch_review_prompt(
        removed[:1500], added[:1500], args.rule_number
    )
    tokens = set(re.findall(r"\w+", removed + " " + added))
    octal_change = None
    if args.rule_number == "7.1":
        for match in re.finditer(r"\b(0[0-7]+)([uUlL]*)\b", removed):
            old = match.group()
            new = str(int(match[1], 8)) + match[2]
            if removed[: match.start()] + new + removed[match.end() :] == added:
                octal_change = old, new
                prompt += (
                    "\nEvidence: "
                    + octal_value_evidence(old)
                    + " Both spellings have the same C value."
                )
                break

    def check_review(result):
        if octal_change:
            check_literal_bases(result.feedback, *octal_change)
        if re.search(
            r"validation feedback|in verification_steps|name the changed C tokens|what changed in the C expression\?|how would you check the change\?",
            str(result),
            re.I,
        ):
            raise ValueError(
                "Describe this C edit directly, without repeating the prompt."
            )
        if octal_change and any(
            not re.search(r"\b" + re.escape(token) + r"\b", result.feedback)
            for token in octal_change
        ):
            raise ValueError(
                f"Explain the actual token change from {octal_change[0]} to {octal_change[1]}."
            )
        if tokens and not tokens.intersection(re.findall(r"\w+", result.feedback)):
            raise ValueError("Explain how the actual C tokens change in this edit.")
        if not result.verification_steps or any(
            "no known verification" in step.lower()
            for step in result.verification_steps
        ):
            raise ValueError("Give one concrete check for the changed expression.")

    return provider.generate_chat(
        messages(prompt, prompt_manager.SYSTEM_PROMPT_REVIEW),
        w.AdvisoryReview,
        validate=check_review,
    )


def protect_shared_object(finding, external_symbols):
    if finding.rule_number == "8.7" and any(
        finding.message.startswith(f"Global variable '{name}'")
        for name in external_symbols
    ):
        finding.patch_preview.can_autopatch = False
        finding.patch_preview.no_patch_reason = "Another uploaded file references this object. Preserve its external linkage."


@tool(PatchRequest, w.ApplicationResult)
def preview_patch(args):
    """Render a deterministic diff against the current version without recording an approval."""
    v = current_finding(args)
    protect_shared_object(v, args.external_symbols)
    pp = v.patch_preview
    source = args.source_code
    candidate = source
    if args.decision == "Manual":
        candidate = args.manual_code if args.manual_code is not None else source
    elif args.decision == "Accept" and pp.can_autopatch:
        candidate = (
            source[: pp.start_offset] + pp.replacement_source + source[pp.end_offset :]
        )
    return w.ApplicationResult(
        success=True,
        modified_code=candidate,
        parse_valid=True,
        patch_preview=pp,
        can_autopatch=pp.can_autopatch,
        patch_actually_changed=candidate != source,
        no_patch_reason=pp.no_patch_reason,
    )


def sign(payload):
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(receipt_key, data, "sha256").hexdigest()


def authenticated(record):
    payload = {k: v for k, v in record.items() if k != "signature"}
    return hmac.compare_digest(sign(payload), str(record.get("signature", "")))


def restore_ids(scan, lineage):
    if lineage:
        if (
            not authenticated(lineage)
            or lineage.get("after") != scan.source_digest
            or lineage.get("file") != scan.file_name
        ):
            raise ValueError("Patch history does not match this version.")
        for v in scan.violations:
            v.stable_id = lineage.get("aliases", {}).get(v.stable_id, v.stable_id)
            if v.patch_preview:
                v.patch_preview.violation_id = v.stable_id


def application(source, violations, manual=None, lineage=None, external_symbols=()):
    if any(not finding.source_digest for finding in violations):
        raise ValueError(
            "Analyze the current source to obtain a versioned finding before applying a patch."
        )
    baseline = analyze(source, violations[0].file if violations else "source.c")
    restore_ids(baseline, lineage)
    for finding in baseline.violations:
        protect_shared_object(finding, external_symbols)
    result = patch_engine.apply_bulk(source, violations, manual, baseline=baseline)
    changed = result.success and source != result.patched_source
    receipt = None
    if changed:
        payload = {
            "file": violations[0].file,
            "before": hashlib.sha256(source.encode()).hexdigest(),
            "after": result.analysis.source_digest,
            "ids": result.applied_ids,
            "decision": "Manual" if manual is not None else "Accept",
        }
        from collections import defaultdict, deque

        remaining = defaultdict(deque)
        applied_ids = set(result.applied_ids)
        for v in baseline.violations:
            if v.stable_id not in applied_ids:
                remaining[
                    (v.rule_number, v.scope_name, v.message, v.ast_evidence)
                ].append(v.stable_id)
        aliases = {}
        for v in result.analysis.violations:
            matches = remaining[
                (v.rule_number, v.scope_name, v.message, v.ast_evidence)
            ]
            if matches:
                previous = matches.popleft()
                if previous != v.stable_id:
                    aliases[v.stable_id] = previous
                    v.stable_id = previous
                    v.patch_preview.violation_id = previous
        payload["aliases"] = aliases
        receipt = {**payload, "signature": sign(payload)}
    return w.ApplicationResult(
        **{
            k: getattr(result, k)
            for k in (
                "success",
                "parse_valid",
                "ops_applied",
                "ops_skipped_already_applied",
                "ops_rejected_validation",
                "ops_rejected_overlap",
                "error",
                "conflicts",
                "analysis",
                "applied_ids",
            )
        },
        receipt=receipt,
        modified_code=result.patched_source,
        patch_actually_changed=changed,
        can_autopatch=changed,
        no_patch_reason=result.error or "",
    )


@tool(PatchRequest, w.ApplicationResult)
def apply_patch(args):
    """Apply one explicit Accept or Manual decision, verify all rules and return a signed receipt."""
    if args.decision not in ("Accept", "Manual") or (
        args.decision == "Manual" and args.manual_code is None
    ):
        raise ValueError(
            "An approved automatic patch or complete manual edit is required."
        )
    return application(
        args.source_code,
        [args.violation],
        args.manual_code if args.decision == "Manual" else None,
        args.lineage,
        args.external_symbols,
    )


@tool(w.BulkInput, w.ApplicationResult)
def apply_bulk_patches(args):
    """Apply exactly the submitted approvals, report conflicts and atomically verify the candidate."""
    return application(
        args.source_code,
        args.violations,
        lineage=args.lineage,
        external_symbols=args.external_symbols,
    )


@tool(w.Arguments, w.Status)
def get_agent_status(args):
    """Probe parser operation, Ollama discovery and installed model, and list registered MCP tools."""
    connected, present, error = provider.status()
    ast, _ = CParserService.parse_code("int status_probe;")
    return w.Status(
        mcp_connected=True,
        tools=list(registry),
        ollama_connected=connected,
        model_available=present,
        model=provider.model_name,
        static_analyzer_available=ast is not None,
        error=error,
    )


async def list_tools(ctx, params):
    return types.ListToolsResult(
        tools=[
            types.Tool(
                name=name,
                description=fn.__doc__,
                input_schema=args.model_json_schema(),
                output_schema=result.model_json_schema(),
            )
            for name, (args, result, fn) in registry.items()
        ]
    )


async def call_tool(ctx, params):
    try:
        args, output, fn = registry[params.name]
        validated = args.model_validate(params.arguments or {})
        result = output.model_validate(
            await asyncio.to_thread(fn, validated)
        ).model_dump(mode="json")
        return types.CallToolResult(content=[], structured_content=result)
    except Exception as exc:
        kind = (
            "ai_unavailable"
            if isinstance(exc, AIUnavailable)
            else "invalid_request"
            if isinstance(exc, (ValidationError, ValueError, KeyError))
            else "tool_failure"
        )
        logger.warning("%s failed (%s)", params.name, kind)
        return types.CallToolResult(
            is_error=True,
            content=[
                types.TextContent(
                    type="text",
                    text=json.dumps({"kind": kind, "error": str(exc)[:1500]}),
                )
            ],
        )


async def run_stdio_server():
    app = Server(
        "misra-workflow", version="1", on_list_tools=list_tools, on_call_tool=call_tool
    )
    async with stdio_server() as streams:
        await app.run(*streams, app.create_initialization_options())


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(run_stdio_server())
