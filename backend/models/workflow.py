from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from backend.models.violation import (
    AnalysisResult,
    PatchResponse,
    RuleViolation,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Source = Annotated[str, Field(max_length=10 * 1024 * 1024)]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceInput(Arguments):
    source_code: Source
    file_name: Text = "source.c"


class AnalysisConfig(Arguments):
    include_patch_previews: bool = True


class AnalyzeInput(SourceInput):
    config: AnalysisConfig = Field(default_factory=AnalysisConfig)


class VerificationInput(SourceInput):
    lineage: dict | None = None
    original_code: Source


class EvidenceInput(Arguments):
    lineage: dict | None = None
    source_code: Source
    violation: RuleViolation


class ChatTurn(Arguments):
    role: Literal["user", "assistant"]
    content: Annotated[str, Field(min_length=1, max_length=1600)]


class ChatInput(Arguments):
    file_name: Text = "source.c"
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)
    selected_rule: str | None = None
    question: Text
    source_code: Source
    violations: list[RuleViolation] = []


class ReviewInput(Arguments):
    original_code: Source
    patched_code: Source
    rule_number: Text


class BulkInput(Arguments):
    external_symbols: list[str] = Field(default_factory=list)
    lineage: dict | None = None
    source_code: Source
    violations: list[RuleViolation]


class RuleInfo(BaseModel):
    rule_number: str
    rule_name: str
    severity: str
    category: str
    description: str


class RulesResult(BaseModel):
    supported_rules_count: int
    rules: list[RuleInfo]


class Status(BaseModel):
    mcp_connected: bool
    tools: list[str]
    ollama_connected: bool
    model: str
    model_available: bool
    static_analyzer_available: bool
    error: str | None = None


class ParseResult(BaseModel):
    parse_valid: bool
    error: str | None
    declarations: int


class VerificationResult(BaseModel):
    baseline: AnalysisResult
    final: AnalysisResult
    introduced: list[RuleViolation]
    verified: bool


class ApplicationResult(PatchResponse):
    receipt: dict | None = None
    parse_valid: bool
    ops_applied: int = 0
    ops_skipped_already_applied: int = 0
    ops_rejected_validation: int = 0
    ops_rejected_overlap: int = 0
    conflicts: list[str] = []
    applied_ids: list[str] = []
    analysis: AnalysisResult | None = None


Brief = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=360)
]


class Explanation(Arguments):
    finding: Brief
    fix: Brief


class EvidenceChoice(Arguments):
    index: int = Field(ge=0)


class ChatReply(Arguments):
    answer: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=460)
    ]


class AdvisoryReview(Arguments):
    feedback: Text
    risks: list[Text]
    verification_steps: list[Text]


class Answer(BaseModel):
    answer: Text
