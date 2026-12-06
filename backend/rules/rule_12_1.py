from backend.rules.base import BaseRule
from backend.models.violation import RuleViolation
from backend.services.parser import CParserService
from pycparser.c_ast import NodeVisitor, BinaryOp, ID, Constant, UnaryOp
import re

# Grouping operators of similar class to allow no parentheses (e.g., a + b + c)
SIMILAR_OPERATORS = [
    {'+', '-'},
    {'*', '/', '%'},
    {'&&'},
    {'||'},
    {'&'},
    {'^'},
    {'|'},
    {'==', '!='},
    {'<', '>', '<=', '>='},
    {'<<', '>>'}
]

def are_similar_ops(op1: str, op2: str) -> bool:
    for group in SIMILAR_OPERATORS:
        if op1 in group and op2 in group:
            return True
    return False

class OperatorPrecedenceVisitor(NodeVisitor):
    """Use AST operand coordinates to identify the specific operator on its source line."""
    def __init__(self,rule,lines,file_name):
        self.rule,self.lines,self.file_name=rule,lines,file_name
        self.violations=[]

    def span(self,node):
        if isinstance(node,(Constant,ID)):
            value = node.value if isinstance(node,Constant) else node.name
            line,start = node.coord.line,node.coord.column-1
            if self.lines[line-1][start:start+len(value)] == value:
                return line,start,start+len(value)
        if isinstance(node,BinaryOp):
            left,right=self.span(node.left),self.span(node.right)
            if left and right and left[0]==right[0]:
                return left[0],left[1],right[2]
        return None

    def operator(self,node):
        left,right=self.span(node.left),self.span(node.right)
        if not left or not right or left[0]!=right[0]:
            return None
        gap=self.lines[left[0]-1][left[2]:right[1]]
        match=re.fullmatch(r"[\s)]*("+re.escape(node.op)+r")[\s(]*",gap)
        return left[2]+match.start(1) if match else None

    def visit_BinaryOp(self,node):
        self.generic_visit(node)
        parent=self.operator(node)
        if parent is None:
            return
        for child in (node.left,node.right):
            if not isinstance(child,BinaryOp) or are_similar_ops(node.op,child.op):
                continue
            inner=self.operator(child)
            bounds=self.span(child)
            if inner is None or not bounds:
                continue
            line,start,end=bounds
            text=self.lines[line-1]
            between=text[min(inner,parent):max(inner,parent)]
            if between.count("(")!=between.count(")"):
                continue
            expression=text[start:end]
            fix=text[:start]+"("+expression+")"+text[end:]
            self.violations.append(RuleViolation(
                rule_number="12.1",rule_name=self.rule.rule_name,severity=self.rule.severity,category=self.rule.category,
                file=self.file_name,line=line,column=child.coord.column,ast_node_type="BinaryOp",
                edit_start_column=start+1,edit_end_column=end+1,
                message=f"Precedence of '{child.op}' inside '{node.op}' is implicit.",
                code_snippet=text.strip(),reason=f"The source relies on C precedence to group {expression}.",
                suggested_fix=fix.strip()))
class Rule_12_1(BaseRule):
    @property
    def rule_number(self) -> str:
        return "12.1"

    @property
    def rule_name(self) -> str:
        return "Operator precedence should be explicit"

    @property
    def severity(self) -> str:
        return "Advisory"

    @property
    def category(self) -> str:
        return "Expressions"

    @property
    def description(self) -> str:
        return "The precedence of operators within expressions should be made explicit by using parentheses."

    def analyze(self, ast, source_code: str, file_name: str) -> list[RuleViolation]:
        source_lines = source_code.splitlines()
        visitor = OperatorPrecedenceVisitor(self, source_lines, file_name)
        visitor.visit(ast)
        return visitor.violations
