from backend.rules.base import BaseRule
from backend.models.violation import RuleViolation
from backend.services.parser import CParserService
from pycparser.c_ast import NodeVisitor, Compound, Return, Break, Continue, Goto, Assignment, FuncCall, UnaryOp, ExprList, For, While, DoWhile, If, EmptyStatement, Cast, Case, Default
import re

class DeadCodeVisitor(NodeVisitor):
    def __init__(self, rule, source_lines, file_name):
        self.rule = rule
        self.source_lines = source_lines
        self.file_name = file_name
        self.violations = []

    def pure(self, node):
        from pycparser import c_ast as c
        if isinstance(node, c.Constant):
            return True
        if isinstance(node, c.ID):
            return node.name in self.plain_scalars and node.name not in self.uncertain
        if isinstance(node, c.BinaryOp):
            return self.pure(node.left) and self.pure(node.right)
        if isinstance(node, c.UnaryOp) and node.op in ("+", "-", "~", "!"):
            return self.pure(node.expr)
        return False

    def visit_Compound(self, node):
        reachable = True
        for item in node.block_items or []:
            if type(item).__name__ in ("Label","Case","Default"):
                reachable = True
            if reachable and self.pure(item):
                line, col = item.coord.line, item.coord.column
                self.violations.append(RuleViolation(
                    rule_number="2.2", rule_name=self.rule.rule_name, severity=self.rule.severity,
                    category=self.rule.category, file=self.file_name, line=line, column=col,
                    code_snippet=self.source_lines[line-1].strip(), ast_node_type=type(item).__name__,
                    message="The result of this expression statement is discarded.",
                    reason="The expression contains only constants, ordinary scalar reads and side-effect-free operators.",
                    suggested_fix="Remove the discarded expression statement."))
            if reachable:
                self.visit(item)
            if isinstance(item,(Return,Break,Continue,Goto)):
                reachable = False

class Rule_2_2(BaseRule):
    @property
    def rule_number(self) -> str:
        return "2.2"

    @property
    def rule_name(self) -> str:
        return "No dead code"

    @property
    def severity(self) -> str:
        return "Required"

    @property
    def category(self) -> str:
        return "Unused Code"

    @property
    def description(self) -> str:
        return "There shall be no dead code. This visitor checks discarded expressions with provably ordinary scalar operands."

    def analyze(self, ast, source_code: str, file_name: str) -> list[RuleViolation]:
        source_lines = source_code.splitlines()
        visitor = DeadCodeVisitor(self, source_lines, file_name)
        from pycparser import c_ast as c
        visitor.plain_scalars, visitor.uncertain = set(), set()
        class Declarations(NodeVisitor):
            def visit_Decl(self, decl):
                simple = isinstance(decl.type, c.TypeDecl) and isinstance(decl.type.type, c.IdentifierType)
                builtin = simple and set(decl.type.type.names) <= set("char short int long signed unsigned float double _Bool".split())
                target = visitor.plain_scalars if builtin and "volatile" not in (decl.quals or []) else visitor.uncertain
                target.add(decl.name)
                self.generic_visit(decl)
        Declarations().visit(ast)
        visitor.visit(ast)
        return visitor.violations
