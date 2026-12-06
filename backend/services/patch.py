"""
PatchService adapter for callers using the service interface.

All real logic lives in backend.services.patch_engine.
Patch operations are implemented in backend.services.patch_engine.
REST preview and apply workflows are handled by the MCP workflow.
"""

from typing import Optional
from backend.models.violation import RuleViolation
from backend.services import patch_engine


class PatchService:
    @staticmethod
    def generate_preview(
        source_code: str,
        violation: RuleViolation,
        decision: str,
        manual_code: Optional[str] = None,
    ) -> str:
        """
        Returns the modified source after applying the given decision.

        - 'Accept'  : apply the rule-specific auto-patch via patch_engine.
        - 'Reject'  : return source unchanged.
        - 'Skip'    : return source unchanged.
        - 'Manual'  : return manual_code if provided, else source unchanged.
        """
        if decision in ("Reject", "Skip"):
            return source_code

        if decision == "Manual":
            return manual_code if manual_code is not None else source_code

        # decision == 'Accept' — delegate to engine
        result = patch_engine.apply_single(source_code, violation)
        # apply_single always returns the original source on failure so
        # callers receive a usable result in every case.
        return result.patched_source
