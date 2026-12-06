"""Answer measurable workspace questions from source and analyzer results."""

import re
from collections import Counter
from backend.services.analysis import analyze
from backend.services.parser import mask_comments, CParserService
from pycparser.c_ast import FuncDef


def file_facts(source, name):
    lines = source.splitlines()
    blank = sum(not line.strip() for line in lines)
    try:
        code = sum(bool(line.strip()) for line in mask_comments(source).splitlines())
    except ValueError:
        code = None
    scan = analyze(source, name, False)
    tree, _ = CParserService.parse_code(source, name)
    return {
        "file": name,
        "total_lines": len(lines),
        "blank_lines": blank,
        "nonblank_lines": len(lines) - blank,
        "code_lines": code,
        "findings": len(scan.violations),
        "severity": dict(Counter(v.severity for v in scan.violations)),
        "rules": dict(Counter(v.rule_number for v in scan.violations)),
        "categories": dict(Counter(v.category for v in scan.violations)),
        "complete": scan.analysis_complete,
        "functions": [node.decl.name for node in tree.ext if isinstance(node, FuncDef)]
        if tree
        else [],
    }


def answer_fact(question, history, facts):
    q = question.strip().lower()
    if re.fullmatch(r"(?:hi|hey|hello|good (?:morning|evening|afternoon))[!.,\s]*", q):
        return f"Hi! Ask me about {facts['file']}, its findings, or a proposed fix."
    if re.fullmatch(r"(?:thanks|thank you|thank you so much)[!.,\s]*", q):
        return "You're welcome. What would you like to review next?"
    count = bool(
        re.search(
            r"how (?:many|much)|\b(?:count|number|total|quantity|loc|size|breakdown)\b",
            q,
        )
    )
    short_followup = len(q.split()) <= 7 and bool(
        re.search(
            r"^(?:and\b|what about\b|how about\b)|^(?:required|advisory|mandatory)[?!.]*$",
            q,
        )
    )
    severity = next(
        (
            s
            for s in ("Required", "Advisory", "Mandatory")
            if re.search(r"\b" + s.lower() + r"\b", q)
        ),
        None,
    )
    line_question = bool(re.search(r"\blines?\b|\bloc\b", q))
    explicit_findings = bool(
        re.search(r"\b(?:findings?|violations?|issues?|errors?)\b", q)
    )
    prior_users = [turn.content.lower() for turn in history if turn.role == "user"]
    prior_lines = bool(
        prior_users and re.search(r"\blines?\b|\bloc\b", prior_users[-1])
    )
    if count and re.search(r"\bfunctions?\b|\broutines?\b", q):
        return (
            f"{facts['file']} defines {len(facts['functions'])} functions: "
            + ", ".join(facts["functions"])
            + "."
        )
    if (
        count
        and not line_question
        and not severity
        and not explicit_findings
        and prior_users
    ):
        previous = prior_users[-1]
        if re.search(
            r"\bfindings?|violations?|issues?|required|advisory|mandatory\b", previous
        ):
            explicit_findings = True
            severity = next(
                (
                    s
                    for s in ("Required", "Advisory", "Mandatory")
                    if s.lower() in previous
                ),
                None,
            )
    if (
        line_question
        and count
        or prior_lines
        and short_followup
        and re.search(r"blank|comment|empty|nonblank", q)
    ):
        if re.search(
            r"\b(?:nonblank|non-blank|nonempty|non-empty)\b|excluding (?:blank|empty)",
            q,
        ):
            return f"{facts['file']} has {facts['nonblank_lines']} nonblank lines."
        if re.search(r"\b(?:blank|empty)\b", q):
            return f"{facts['file']} has {facts['blank_lines']} blank lines."
        if (
            re.search(r"without comments|excluding comments|code.only|source lines", q)
            and facts["code_lines"] is not None
        ):
            return f"{facts['file']} has {facts['code_lines']} nonblank code lines after removing comments, including directives and brace-only lines."
        return f"{facts['file']} contains {facts['total_lines']} total lines, including {facts['blank_lines']} blank lines ({facts['nonblank_lines']} nonblank)."
    category = next((c for c in facts["categories"] if c.lower() in q), None)
    rule = re.search(r"\b(\d+\.\d+)\b", q)
    # Follow-ups can name a severity directly, without repeating 'violations'.
    if (count and (severity or explicit_findings or category or rule)) or (
        short_followup and severity
    ):
        if severity:
            value = facts["severity"].get(severity, 0)
            result = f"{value} of the {facts['findings']} current findings are {severity.lower()}."
        elif rule:
            result = f"There are {facts['rules'].get(rule[1], 0)} findings for rule {rule[1]} in {facts['file']}."
        elif category:
            result = f"There are {facts['categories'][category]} {category.lower()} findings in {facts['file']}."
        else:
            result = f"The current analysis lists {facts['findings']} findings in {facts['file']}."
            if re.search(r"breakdown|each|by (?:severity|category)|types", q):
                result += (
                    " "
                    + ", ".join(
                        f"{facts['severity'].get(s, 0)} {s.lower()}"
                        for s in ("Required", "Advisory", "Mandatory")
                    )
                    + "."
                )
        return result + (
            ""
            if facts["complete"]
            else " Analysis is incomplete, so these counts are provisional."
        )
    return None
