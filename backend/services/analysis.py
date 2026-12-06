"""Deterministic, per-translation-unit analysis shared by MCP tools and verification."""

from collections import Counter, defaultdict
from hashlib import sha256
import re
import shutil
import subprocess
from pycparser import c_ast, c_generator
from backend.models.violation import AnalysisResult, generate_stable_id
from backend.rules import ALL_RULES
from backend.services.parser import CParserService


def analyze(source_code: str, file_name: str, previews: bool = True) -> AnalysisResult:
    from backend.services.patch_engine import generate_patch_preview

    digest = sha256(source_code.encode()).hexdigest()
    result = AnalysisResult(
        file_name=file_name,
        source_code=source_code,
        violations=[],
        success=False,
        parse_valid=False,
        analysis_complete=False,
        compliance_score=0,
        source_digest=digest,
    )
    ast, error = CParserService.parse_code(source_code, file_name)
    if error:
        result.error = error
        result.limitations.append(error)
        return result
    result.parse_valid = True
    result.limitations = [
        "Single translation unit. External references, target ABI and run-time behavior are unverified.",
        "No target build, link or runtime measurements were run.",
    ]
    incomplete_input = False
    if re.search(r"^\s*#\s*include\b", source_code, re.M):
        result.limitations.append(
            "Standard includes use modeled declarations. Target header contents and ABI are outside the modeled scope."
        )
    locations = defaultdict(list)

    def collect(node, scope):
        if isinstance(node, c_ast.FuncDef):
            scope = node.decl.name
        if node.coord:
            locations[node.coord.line, node.coord.column].append((node, scope))
        for _, child in node.children():
            collect(child, scope)

    collect(ast, "__global__")
    # Detect missing header symbols instead of treating unknown names as integers.
    if any("modeled" in note for note in result.limitations):
        from backend.services.parser import HEADER_MODEL

        declared = {
            n.name
            for group in locations.values()
            for n, _ in group
            if isinstance(n, (c_ast.Decl, c_ast.Enumerator))
        }
        included = re.findall(r"^\s*#\s*include\s*<([\w.]+)>", source_code, re.M)
        for header in included:
            declared.update(
                re.findall(r"\b([A-Za-z_]\w*)\s*\(", HEADER_MODEL.get(header, ""))
            )
        if "stdbool.h" in included:
            declared.update(("true", "false"))
        referenced = {
            n.name
            for group in locations.values()
            for n, _ in group
            if isinstance(n, c_ast.ID)
        }
        missing = referenced - declared
        if missing:
            incomplete_input = True
            result.limitations.append(
                "Unresolved identifiers in header model: "
                + ", ".join(sorted(missing)[:12])
            )
    occurrences = Counter()
    generator = c_generator.CGenerator()
    preferred = {
        "2.7": "Decl",
        "7.1": "Constant",
        "8.4": "FuncDef",
        "8.7": "Decl",
        "14.4": "ID",
        "16.4": "Switch",
    }
    for rule in ALL_RULES:
        try:
            findings = rule.analyze(ast, source_code, file_name)
            for v in findings:
                nodes = locations[v.line, v.column]
                wanted = (
                    v.ast_node_type
                    if v.ast_node_type != "Unknown"
                    else preferred.get(v.rule_number)
                )
                node, scope = next(
                    ((n, s) for n, s in nodes if type(n).__name__ == wanted),
                    nodes[0] if nodes else (None, "unknown"),
                )
                evidence = ""
                if node is not None:
                    v.ast_node_type, v.scope_name = type(node).__name__, scope
                    # Record the actual expression or declaration at the diagnostic coordinate.
                    v.ast_start_line, v.ast_start_col = v.line, v.column
                    target = node.decl if isinstance(node, c_ast.FuncDef) else node
                    if not isinstance(target, (c_ast.Compound, c_ast.Switch)):
                        evidence = generator.visit(target)[:400]
                v.ast_evidence = evidence
                key = generate_stable_id(
                    v.rule_number,
                    v.ast_node_type,
                    scope,
                    file_name + "|" + v.message + "|" + evidence,
                )
                occurrences[key] += 1
                v.stable_id = f"{key}_{occurrences[key]}"
                v.source_digest = digest
                if previews:
                    v.patch_preview = generate_patch_preview(source_code, v)
            result.violations.extend(findings)
            result.rules_executed.append(rule.rule_number)
        except Exception as exc:
            result.rule_failures[rule.rule_number] = str(exc) or type(exc).__name__
    result.analysis_complete = not result.rule_failures and not incomplete_input
    result.success = result.parse_valid
    if result.analysis_complete:
        result.compliance_score = 100 * (
            1 - len({v.rule_number for v in result.violations}) / len(ALL_RULES)
        )
    return result


def compare(initial: AnalysisResult, final: AnalysisResult):
    # A multiset comparison preserves repeated findings at different source locations.
    def signature(v):
        return (v.rule_number, v.scope_name, v.message, v.ast_evidence)

    counts = Counter(map(signature, initial.violations))
    introduced = []
    for v in final.violations:
        key = signature(v)
        if counts[key]:
            counts[key] -= 1
        else:
            introduced.append(v)
    return introduced


def check_syntax(result):
    """Run a host C99 syntax-only check after successful parsing. Never execute user code."""
    if not result.analysis_complete:
        return
    compiler = shutil.which("clang") or shutil.which("gcc")
    if not compiler:
        result.compiler_status = "unavailable"
        return
    result.compiler = compiler
    try:
        check = subprocess.run(
            [
                compiler,
                "-std=c99",
                "-fsyntax-only",
                "-Werror=implicit-function-declaration",
                "-x",
                "c",
                "-",
            ],
            input=result.source_code.encode("utf-8"),
            capture_output=True,
            timeout=12,
        )
        result.compiler_status = "passed" if check.returncode == 0 else "failed"
        if check.returncode:
            result.error = check.stderr.decode("utf-8", errors="replace")[:800]
    except (TimeoutError, subprocess.TimeoutExpired, OSError) as exc:
        result.compiler_status = "failed"
        result.error = f"Host syntax check failed: {exc}"
    if result.compiler_status == "failed":
        result.analysis_complete = False
        result.compliance_score = 0
