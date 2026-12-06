"""
Load the Markdown template used for advisory patch reviews.

Finding explanations and code conversations use their current inline,
evidence-oriented prompt paths.
"""

import os
import logging

logger = logging.getLogger("mcp_prompt_manager")

class PromptManager:
    """Load and interpolate the active patch-review template."""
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
