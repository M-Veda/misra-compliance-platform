"""
Markdown template loader. Patch review uses this layer at runtime;
explanations and conversational answers primarily use inline evidence prompts.
The explanation and code-QA builders remain compatibility helpers.
"""

import os
import logging
from typing import Dict, Any

logger = logging.getLogger("mcp_prompt_manager")

class PromptManager:
    """
    Load and interpolate the retained prompt templates.
    """
    SYSTEM_PROMPT_EXPERT = (
        "You are a C code reviewer using the supplied analyzer evidence. "
        "Respond strictly with valid JSON; do not claim certification."
    )
    SYSTEM_PROMPT_QA = (
        "You are a C code reviewer. Answer the question briefly using the supplied source and observations."
    )
    SYSTEM_PROMPT_REVIEW = "Write a short C code review in JSON. Describe the proposed change and one concrete check the developer can perform."

    def __init__(self, templates_dir: str = None):
        if templates_dir is None:
            templates_dir = os.path.join(os.path.dirname(__file__), "prompts")
        self.templates_dir = os.path.abspath(templates_dir)
        self._cache: Dict[str, str] = {}

    def get_template(self, template_name: str) -> str:
        """
        Loads a markdown prompt template file by name.
        """
        if template_name in self._cache:
            return self._cache[template_name]

        filename = f"{template_name}.md" if not template_name.endswith(".md") else template_name
        filepath = os.path.join(self.templates_dir, filename)

        if not os.path.exists(filepath):
            logger.error(f"Prompt template file not found: {filepath}")
            raise FileNotFoundError(f"Prompt template file not found: {filepath}")

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        self._cache[template_name] = content
        return content

    def build_misra_explanation_prompt(self, violation_data: Dict[str, Any], source_code: str = "") -> str:
        """
        Builds a structured MISRA violation explanation prompt from template.
        """
        template = self.get_template("misra_explanation")
        return template.format(
            rule_number=violation_data.get("rule_number", "Unknown"),
            ast_node_type=violation_data.get("ast_node_type","unknown"),
            scope_name=violation_data.get("scope_name","unknown"),
            ast_evidence=violation_data.get("ast_evidence") or "not available",
            rule_name=violation_data.get("rule_name", "Unknown"),
            severity=violation_data.get("severity", "Unknown"),
            category=violation_data.get("category", "Unknown"),
            file=violation_data.get("file", "Unknown"),
            line=violation_data.get("line", 1),
            column=violation_data.get("column", 1),
            message=violation_data.get("message", "No violation message provided"),
            reason=violation_data.get("reason", "MISRA rule violation detected"),
            suggested_fix=violation_data.get("suggested_fix", "No fix available"),
            code_snippet=violation_data.get("code_snippet", "N/A"),
            source_code=source_code or "N/A"
        )

    def build_code_qa_prompt(self, question: str, file_content: str, violations_summary: str) -> str:
        """
        Builds an interactive code QA prompt from template.
        """
        template = self.get_template("code_qa")
        return template.format(
            question=question,
            file_content=file_content or "No source code provided.",
            violations_summary=violations_summary or "No violations summary available."
        )

    def build_patch_review_prompt(self, original_code: str, patched_code: str, rule_number: str) -> str:
        """
        Builds a patch review prompt from template.
        """
        template = self.get_template("patch_review")
        return template.format(
            rule_number=rule_number,
            original_code=original_code,
            patched_code=patched_code
        )

# Global singleton instance
prompt_manager = PromptManager()
