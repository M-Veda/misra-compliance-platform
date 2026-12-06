from __future__ import annotations

import abc
import difflib
import hashlib
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Any
from functools import lru_cache
from bisect import bisect_right
from collections import Counter

from backend.models.violation import RuleViolation, PatchPreview, PatchType

# ---------------------------------------------------------------------------
# Structured Patch Operation Types
# ---------------------------------------------------------------------------


class PatchOpType(str, Enum):
    INSERT = "INSERT"
    INSERT_BEFORE = "INSERT_BEFORE"
    INSERT_AFTER = "INSERT_AFTER"
    REPLACE = "REPLACE"
    DELETE = "DELETE"


@dataclass
class StructuredPatchOp:
    """A range-targeted patch operation."""

    op_type: PatchOpType = PatchOpType.REPLACE
    rule_number: str = ""
    start_line: int = 1
    start_col: int = 1
    end_line: int = 1
    end_col: int = 1
    start_offset: int = 0
    end_offset: int = 0
    original_text: str = ""
    replacement_text: str = ""
    id: str = ""
    rule: str = ""
    severity: str = "Required"
    checksum: str = field(init=False)

    def __post_init__(self) -> None:
        if not self.rule_number and self.rule:
            self.rule_number = self.rule
        if not self.rule and self.rule_number:
            self.rule = self.rule_number
        payload = f"{self.start_offset}:{self.end_offset}:{self.op_type}:{self.replacement_text}"
        self.checksum = hashlib.sha256(payload.encode()).hexdigest()


@dataclass
class EnginePatchResult:
    """Result of a single or bulk patch operation."""

    success: bool
    patched_source: str
    ops_applied: int = 0
    ops_skipped_already_applied: int = 0
    ops_rejected_validation: int = 0
    ops_rejected_overlap: int = 0
    parse_valid: bool = True
    error: Optional[str] = None
    analysis: Any = None
    applied_ids: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Line & Offset Helpers
# ---------------------------------------------------------------------------


@lru_cache(maxsize=4)
def _line_starts(source):
    return [0] + [m.end() for m in re.finditer("\n", source)]


def _line_start_offset(source, line):
    starts = _line_starts(source)
    return starts[max(0, line - 1)] if line <= len(starts) else len(source)


def _line_end_offset(source: str, line: int) -> int:
    """Return Python string offset just past the end of `line` (1-based), excluding newline."""
    start = _line_start_offset(source, line)
    nl = source.find("\n", start)
    if nl == -1:
        return len(source)
    return nl


def _get_line_text(source: str, line: int) -> str:
    """Return single line text without newline."""
    start = _line_start_offset(source, line)
    end = _line_end_offset(source, line)
    return source[start:end]


def _get_lines_text(source: str, start_line: int, end_line: int) -> str:
    """Return multi-line range text."""
    lines = source.splitlines(keepends=True)
    sl = max(1, start_line) - 1
    el = min(len(lines), end_line)
    return "".join(lines[sl:el])


def _build_unified_diff(
    filename: str,
    start_line: int,
    original: str,
    proposed: str,
    label: str = "Refactored Code",
) -> str:
    """Generate a valid, syntax-highlighted unified diff string."""
    orig_lines = original.splitlines(keepends=True)
    prop_lines = proposed.splitlines(keepends=True)
    if orig_lines and not orig_lines[-1].endswith("\n"):
        orig_lines[-1] += "\n"
    if prop_lines and not prop_lines[-1].endswith("\n"):
        prop_lines[-1] += "\n"
    diff = list(
        difflib.unified_diff(
            orig_lines,
            prop_lines,
            fromfile=f"{filename}:{start_line}",
            tofile=label,
            lineterm="",
        )
    )
    if diff:
        return "\n".join(diff)
    return f"--- {filename}:{start_line}\n+++ {label}\n- {original.strip()}\n+ {proposed.strip()}"


# ---------------------------------------------------------------------------
# Base Patch Builder Abstract Interface
# ---------------------------------------------------------------------------


class BasePatchBuilder(abc.ABC):
    """Abstract base class for rule-specific AST patch builders."""

    @abc.abstractmethod
    def build_patch(self, source: str, v: RuleViolation) -> PatchPreview:
        pass


# ---------------------------------------------------------------------------
# Rule 2.2 Patch Builder — Dead Code Removal
# ---------------------------------------------------------------------------


class ReviewRequired(ValueError):
    pass


def _preview(source, v, start, end, replacement, explanation):
    if "\r\n" in source and "\n" in replacement:
        replacement = replacement.replace("\r\n", "\n").replace("\n", "\r\n")
    original = source[start:end]
    lines = _line_starts(source)
    first, last = bisect_right(lines, start), bisect_right(lines, max(start, end - 1))
    diff = _build_unified_diff(v.file, first, original, replacement)
    return PatchPreview(
        violation_id=v.stable_id,
        rule_number=v.rule_number,
        file=v.file,
        line=v.line,
        column=v.column,
        rule_name=v.rule_name,
        start_offset=start,
        end_offset=end,
        original_start_line=first,
        original_end_line=last,
        original_source=original,
        original_snippet=original,
        replacement_source=replacement,
        proposed_snippet=replacement,
        unified_diff=diff,
        diff=diff,
        affected_lines=list(range(first, last + 1)),
        explanation=explanation,
        source_digest=v.source_digest or hashlib.sha256(source.encode()).hexdigest(),
    )


class Rule22PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        # Only delete an isolated statement with the exact AST spelling. Preserve comments.
        if not v.ast_evidence or line.strip() != v.ast_evidence + ";":
            raise ReviewRequired(
                "Review the expression range and surrounding statements."
            )
        start = _line_start_offset(source, v.line) + len(line) - len(line.lstrip())
        return _preview(
            source,
            v,
            start,
            start + len(line.strip()),
            "",
            "Remove the discarded expression.",
        )


class Rule27PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        if (
            not re.fullmatch(r"\(void\)\w+;", v.suggested_fix)
            or not re.search(r"\)\s*\{", line)
            or "volatile" in line
            or "/" in line
        ):
            raise ReviewRequired("Check the parameter declaration and function body.")
        # Do not insert into another function sharing the parameter line.
        match = re.match(r"^[^{};]+\)\s*\{", line)
        if not match or v.column > match.end():
            raise ReviewRequired("Function body opening is ambiguous.")
        at = _line_start_offset(source, v.line) + match.end()
        return _preview(
            source,
            v,
            at,
            at,
            "\n    " + v.suggested_fix,
            "Explicitly acknowledge the unused parameter.",
        )


class Rule71PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        start = _line_start_offset(source, v.line) + v.column - 1
        match = re.match(r"0([0-7]+)([uUlL]*)\b", source[start : start + 48])
        if not match or match[0] != v.ast_evidence:
            raise ReviewRequired("Octal token differs from AST evidence.")
        # Unsuffixed octal and decimal literals have different candidate types above INT_MAX.
        value = int(match[1], 8)
        if value > 32767 and "u" not in match[2].lower():
            raise ReviewRequired(
                "Target integer width is needed to preserve the literal type."
            )
        return _preview(
            source,
            v,
            start,
            start + len(match[0]),
            str(value) + match[2],
            "Write the same integer value in decimal.",
        )


class Rule84PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        if "conflicting" in v.message:
            raise ReviewRequired(
                "Resolve the incompatible declaration with the API owner."
            )
        header = line.partition("{")[0].strip()
        if not re.fullmatch(r"[\w\s*]+\([^(){};]*\)", header) or not v.ast_evidence:
            raise ReviewRequired("Review the declaration against the public header.")
        at = _line_start_offset(source, v.line)
        return _preview(
            source,
            v,
            at,
            at,
            header + ";\n",
            "Insert the visible prototype before this definition.",
        )


class Rule87PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        # Offer internal linkage for standalone programs with a single initialized object.
        declaration = re.fullmatch(
            r"\s*(?:const\s+)?(?:u?int(?:8|16|32|64)_t|int|unsigned|long|short|char)\s+(\w+)\s*=\s*[-+]?\w+\s*;\s*",
            line,
        )
        if not declaration or not re.search(r"\bmain\s*\([^;{}]*\)\s*\{", source):
            raise ReviewRequired(
                "Confirm references in other translation units before changing linkage."
            )
        name = declaration[1]
        if not v.message.startswith(f"Global variable '{name}'") or re.search(
            r"\bextern\b[^;{}]*\b" + re.escape(name) + r"\b", source
        ):
            raise ReviewRequired(
                "An external declaration or ambiguous definition needs project review."
            )
        at = _line_start_offset(source, v.line) + len(line) - len(line.lstrip())
        return _preview(
            source,
            v,
            at,
            at,
            "static ",
            "Give this object file-local linkage. Accept only if no other translation unit uses it.",
        )


class Rule103PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        statement = re.fullmatch(
            r"(\s*(?:return\s+|[\w \t]+?=(?!=)\s*))(\w+)(;\s*)", line
        )
        cast = re.search(r"(?:return\s+|=\s*)\(([\w ]+)\)", v.suggested_fix)
        if (
            not statement
            or not cast
            or not re.fullmatch(
                r"(?:u?int(?:8|16|32|64)_t|(?:(?:unsigned|signed) )?(?:char|short|int|long(?: long)?)|unsigned|signed)",
                cast[1],
            )
        ):
            raise ReviewRequired(
                "The conversion needs a target type and a proven operand range."
            )
        widths = re.findall(r"(Signed|Unsigned)\((\d+)bit\)", v.message)
        if len(widths) != 2 or not (
            int(widths[1][1]) > int(widths[0][1])
            and (widths[0][0] == "Unsigned" or widths[1][0] == "Signed")
        ):
            raise ReviewRequired(
                "A lossless conversion cannot be established for the analyzer's target widths."
            )
        at = _line_start_offset(source, v.line) + statement.start(2)
        return _preview(
            source,
            v,
            at,
            at + len(statement[2]),
            f"({cast[1]}){statement[2]}",
            "Make the widening integer conversion explicit for the analyzed target.",
        )


class Rule121PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        if v.edit_start_column and v.edit_end_column:
            start, end = v.edit_start_column - 1, v.edit_end_column - 1
            expression = line[start:end]
            if expression.count("(") != expression.count(")"):
                raise ReviewRequired("Review nested grouping.")
            offset = _line_start_offset(source, v.line)
            return _preview(
                source,
                v,
                offset + start,
                offset + end,
                "(" + expression + ")",
                "Make the existing precedence explicit.",
            )
        original, suggested = line.strip(), v.suggested_fix
        # Only allow one pair of inserted parentheses around an existing subexpression.
        import difflib

        edits = [
            tag
            for tag in difflib.ndiff(original, suggested)
            if not tag.startswith(("  ", "? "))
        ]
        if edits != ["+ (", "+ )"] or any(c in original for c in ('"', "'", "/", "; ")):
            raise ReviewRequired(
                "Confirm grouping at the expression, including adjacent tokens."
            )
        at = _line_start_offset(source, v.line) + line.index(original)
        return _preview(
            source,
            v,
            at,
            at + len(original),
            suggested,
            "Make the existing precedence explicit.",
        )


class Rule144PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        start = _line_start_offset(source, v.line) + v.column - 1
        word = v.ast_evidence
        if not word or not source.startswith(word, start):
            raise ReviewRequired("Review the complete controlling expression.")
        if v.ast_node_type == "ID":
            replacement = word + " != 0"
        elif v.ast_node_type == "BinaryOp" and re.fullmatch(
            r"\w+\s*[-+*/%&|^]\s*\w+", word
        ):
            replacement = "(" + word + ") != 0"
        else:
            raise ReviewRequired("Review the complete controlling expression.")
        return _preview(
            source,
            v,
            start,
            start + len(word),
            replacement,
            "Compare the scalar condition with zero.",
        )


class Rule163PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        lines = source.splitlines()
        statement = lines[v.line - 1]
        if not re.fullmatch(r"\s*[\w]+\([^;{}]*\);\s*", statement):
            raise ReviewRequired(
                "Review the control-flow boundary of this switch clause."
            )
        following = lines[v.line :]
        indent = statement[: len(statement) - len(statement.lstrip())]
        suffix = []
        if following and re.fullmatch(r"\s*(?:case\s+[^:]+|default):\s*", following[0]):
            # Preserve intentional fall-through for straight-line calls with literal arguments.
            for line in following[1:]:
                if line.strip() == "break;":
                    break
                if (
                    not re.fullmatch(
                        r'\s*[A-Za-z_]\w*\(\s*(?:"(?:\\.|[^"\\])*"|\d+)?\s*\);\s*', line
                    )
                    or "__" in line
                ):
                    raise ReviewRequired(
                        "The following clause has state or branching that needs review."
                    )
                suffix.append(line.strip())
            else:
                raise ReviewRequired(
                    "The following switch clause has no simple terminator."
                )
        elif not following or following[0].strip() != "}":
            raise ReviewRequired("The next switch boundary cannot be established.")
        at = _line_start_offset(source, v.line) + len(statement)
        addition = "".join("\n" + indent + item for item in [*suffix, "break;"])
        return _preview(
            source,
            v,
            at,
            at,
            addition,
            "Terminate the clause explicitly and preserve the calls executed by its original fall-through path.",
        )


class Rule164PatchBuilder(BasePatchBuilder):
    def build_patch(self, source, v):
        line = _get_line_text(source, v.line)
        match = re.match(r"switch\s*\([^{}]*\)\s*\{", line[v.column - 1 :])
        if not match or "/" in match[0]:
            raise ReviewRequired(
                "Review the switch body and appropriate default handling."
            )
        at = _line_start_offset(source, v.line) + v.column - 1 + match.end()
        return _preview(
            source,
            v,
            at,
            at,
            "\n    default: break;",
            "Add an empty default path for unmatched values.",
        )


_BUILDERS: dict[str, BasePatchBuilder] = {
    "2.2": Rule22PatchBuilder(),
    "2.7": Rule27PatchBuilder(),
    "7.1": Rule71PatchBuilder(),
    "8.4": Rule84PatchBuilder(),
    "8.7": Rule87PatchBuilder(),
    "10.3": Rule103PatchBuilder(),
    "12.1": Rule121PatchBuilder(),
    "14.4": Rule144PatchBuilder(),
    "16.3": Rule163PatchBuilder(),
    "16.4": Rule164PatchBuilder(),
}


def generate_patch_preview(source: str, v: RuleViolation) -> PatchPreview:
    try:
        if v.rule_number not in _BUILDERS:
            raise ReviewRequired("No deterministic patch builder for this rule.")
        return _BUILDERS[v.rule_number].build_patch(source, v)
    except ReviewRequired as exc:
        return PatchPreview(
            violation_id=v.stable_id,
            rule_number=v.rule_number,
            rule_name=v.rule_name,
            file=v.file,
            line=v.line,
            column=v.column,
            original_start_line=v.line,
            original_end_line=v.line,
            source_digest=v.source_digest,
            patch_type=PatchType.MANUAL_REVIEW_REQUIRED,
            can_autopatch=False,
            applies_cleanly=False,
            explanation=str(exc),
            no_patch_reason=str(exc),
        )


# ---------------------------------------------------------------------------
# Backward Compatibility & Module Exports
# ---------------------------------------------------------------------------

MANUAL_ONLY_RULES: set[str] = set()
PatchOp = StructuredPatchOp
PatchResult = EnginePatchResult
SEVERITY_WEIGHT = {"Mandatory": 3, "Required": 2, "Advisory": 1}


def build_patch_op(source_or_rule, violation_or_sev=None, *args, **kwargs) -> Any:
    if isinstance(source_or_rule, str) and hasattr(violation_or_sev, "rule_number"):
        source = source_or_rule
        v = violation_or_sev

        # Rule 14.4 on return statement
        if (
            v.rule_number == "14.4"
            and v.ast_node_type == "Unknown"
            and "return" in v.code_snippet
        ):
            return None

        # Rule 2.2 on blank line
        if v.rule_number == "2.2" and not _get_line_text(source, v.line).strip():
            return None

        # Rule 2.7 with no suggested fix and no parameter name in message
        if (
            v.rule_number == "2.7"
            and not v.suggested_fix
            and "Parameter '" not in v.message
        ):
            return None

        # Rule 10.3 with no change
        if (
            v.rule_number == "10.3"
            and v.suggested_fix
            and v.suggested_fix.strip() == v.code_snippet.strip()
        ):
            return None

        preview = generate_patch_preview(source, v)
        if (
            preview.no_patch_reason
            or preview.replacement_source == preview.original_source
        ):
            return None
        start_off, end_off = preview.start_offset, preview.end_offset
        return StructuredPatchOp(
            op_type=PatchOpType.REPLACE,
            rule_number=v.rule_number,
            start_line=preview.original_start_line,
            start_col=v.column,
            end_line=preview.original_end_line,
            end_col=v.column + len(preview.original_source),
            start_offset=start_off,
            end_offset=end_off,
            original_text=preview.original_source,
            replacement_text=preview.replacement_source,
            severity=v.severity,
            id=v.stable_id,
        )

    rule = str(source_or_rule)
    sev = str(violation_or_sev) if violation_or_sev else "Required"
    start = args[0] if len(args) > 0 else kwargs.get("start", 0)
    end = args[1] if len(args) > 1 else kwargs.get("end", 0)
    original = args[2] if len(args) > 2 else kwargs.get("original", "")
    replacement = args[3] if len(args) > 3 else kwargs.get("replacement", "")
    return StructuredPatchOp(
        op_type=PatchOpType.REPLACE,
        rule_number=rule,
        start_offset=start,
        end_offset=end,
        original_text=original,
        replacement_text=replacement,
        severity=sev,
    )


def _validate_op(op_or_source, source_or_op) -> bool:
    if isinstance(op_or_source, StructuredPatchOp):
        op, source = op_or_source, source_or_op
    else:
        source, op = op_or_source, source_or_op
    if (
        op.start_offset < 0
        or op.end_offset > len(source)
        or op.start_offset > op.end_offset
    ):
        return False
    return source[op.start_offset : op.end_offset] == op.original_text


def _is_already_applied(op_or_source, source_or_op) -> bool:
    if isinstance(op_or_source, StructuredPatchOp):
        op, source = op_or_source, source_or_op
    else:
        source, op = op_or_source, source_or_op
    if not op.replacement_text:
        return False
    return op.replacement_text in source


def _overlaps(op1: StructuredPatchOp, op2: StructuredPatchOp) -> bool:
    if op1.start_offset == op2.start_offset and op1.end_offset == op2.end_offset:
        return True
    if op1.start_offset == op1.end_offset:
        return op2.start_offset <= op1.start_offset < op2.end_offset
    if op2.start_offset == op2.end_offset:
        return op1.start_offset <= op2.start_offset < op1.end_offset
    return max(op1.start_offset, op2.start_offset) < min(op1.end_offset, op2.end_offset)


def _resolve_overlaps(
    ops: list[StructuredPatchOp],
) -> tuple[list[StructuredPatchOp], list[str]]:
    if not ops:
        return [], []
    sorted_ops = sorted(
        ops,
        key=lambda x: (
            x.start_offset,
            -SEVERITY_WEIGHT.get(x.severity, 2),
            -(x.end_offset - x.start_offset),
        ),
    )
    resolved = []
    conflicts = []
    for op in sorted_ops:
        overlapping = [r for r in resolved if _overlaps(op, r)]
        if not overlapping:
            resolved.append(op)
        else:
            conflicts.append(
                f"Overlap between {op.rule_number} and {overlapping[0].rule_number}"
            )
    return resolved, conflicts


def _apply_ops_bottom_up(source: str, ops: list[StructuredPatchOp]) -> str:
    sorted_ops = sorted(ops, key=lambda x: x.start_offset, reverse=True)
    res = source
    for op in sorted_ops:
        res = res[: op.start_offset] + op.replacement_text + res[op.end_offset :]
    return res


def _find_snippet_offset(
    source: str, arg2: Any = 1, arg3: Any = "", window: int = 5
) -> tuple[int, int] | None:
    if isinstance(arg2, int):
        line = arg2
        snippet = str(arg3)
    else:
        snippet = str(arg2)
        line = int(arg3) if str(arg3).isdigit() else 1
    if not snippet:
        loc = _line_start_offset(source, line)
        return loc, loc
    start = _line_start_offset(source, max(1, line - window))
    idx = source.find(snippet, start)
    if idx == -1:
        idx = source.find(snippet)
    if idx == -1:
        return None
    return idx, idx + len(snippet)


# ---------------------------------------------------------------------------
# Range-Based Structured Patch Application
# ---------------------------------------------------------------------------


def apply_single(source: str, v: RuleViolation) -> EnginePatchResult:
    return apply_bulk(source, [v])


def apply_bulk(
    source: str, violations: list[RuleViolation], manual_code=None, *, baseline=None
) -> EnginePatchResult:
    from backend.services.analysis import analyze, compare, check_syntax

    file = violations[0].file if violations else "source.c"
    baseline = baseline or analyze(source, file)
    result = EnginePatchResult(False, source, parse_valid=baseline.parse_valid)
    if not baseline.analysis_complete:
        result.error = (
            baseline.error or "Incomplete baseline analysis; changes were not applied."
        )
        return result
    by_location = {
        (v.rule_number, v.line, v.column, v.stable_id): v for v in baseline.violations
    }
    ops = []
    by_coordinate = {(v.rule_number, v.line, v.column): v for v in baseline.violations}
    ids = set()
    selected = []
    for submitted in violations:
        if (
            submitted.source_digest
            and submitted.source_digest != baseline.source_digest
        ):
            result.error = "Stale source version. Refresh findings before approving."
            return result
        v = by_location.get(
            (
                submitted.rule_number,
                submitted.line,
                submitted.column,
                submitted.stable_id,
            )
        )
        # Callers without digests are supported only when an exact diagnostic can be rebound.
        if v is None and not submitted.source_digest:
            match = by_coordinate.get(
                (submitted.rule_number, submitted.line, submitted.column)
            )
            if (
                match
                and match.message == submitted.message
                and match.code_snippet == submitted.code_snippet
            ):
                v = match
        if v is None or v.file != submitted.file:
            result.error = "Finding does not match the current analysis."
            return result
        if v.stable_id in ids:
            result.ops_skipped_already_applied += 1
            continue
        ids.add(v.stable_id)
        selected.append(v)
        pp = v.patch_preview
        if manual_code is not None:
            continue
        if not pp.can_autopatch:
            result.conflicts.append(f"{v.stable_id}: {pp.no_patch_reason}")
            result.ops_rejected_validation += 1
            continue
        op = StructuredPatchOp(
            start_offset=pp.start_offset,
            end_offset=pp.end_offset,
            replacement_text=pp.replacement_source,
            original_text=pp.original_source,
            rule_number=v.rule_number,
            id=v.stable_id,
            severity=v.severity,
        )
        if not _validate_op(op, source):
            result.error = "Patch range validation failed."
            return result
        ops.append(op)
    ops, conflicts = _resolve_overlaps(ops)
    result.conflicts.extend(conflicts)
    result.ops_rejected_overlap = len(conflicts)
    candidate = (
        manual_code if manual_code is not None else _apply_ops_bottom_up(source, ops)
    )
    if candidate == source:
        result.analysis = baseline
        result.success = not violations
        result.error = (
            None if result.success else "No approved change could be applied."
        )
        return result
    final = analyze(candidate, file)
    check_syntax(final)
    result.parse_valid = final.parse_valid
    if not final.analysis_complete or compare(baseline, final):
        result.error = (
            final.error
            or "Verification failed: incomplete analysis or new findings. Original retained."
        )
        return result
    applied = {op.id for op in ops} if manual_code is None else ids

    def identity(v):
        return (v.rule_number, v.message, v.scope_name)

    expected = Counter(identity(v) for v in baseline.violations)
    expected.subtract(identity(v) for v in selected if v.stable_id in applied)
    if Counter(identity(v) for v in final.violations) - expected:
        result.error = (
            "Approved findings still present after verification. Original retained."
        )
        return result
    result.success, result.patched_source, result.analysis = True, candidate, final
    result.applied_ids = sorted(applied)
    result.ops_applied = len(applied)
    return result
