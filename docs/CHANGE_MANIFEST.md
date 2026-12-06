# Publication change manifest

Change-set snapshot: 2026-12-06, relative to the pre-publication `origin/main` commit `bcd3130c0b445fa360ff68249db60de8bd1fb64b`.

This manifest records the complete change set that was published through [Pull Request #1](https://github.com/M-Veda/misra-compliance-platform/pull/1). The counts below describe that historical comparison, not the current number of files changed on `main`.

**19 added, 50 modified, 7 removed; 76 files total.**

## Publication result

- Status: **Merged and published**.
- Pull request: [#1 — Update MISRA review workflow and synchronize verified documentation](https://github.com/M-Veda/misra-compliance-platform/pull/1).
- Merge commit on `main`: `966012b5b3880460da52865b353a9a1eee9dd952`.
- Default branch: `main`.
- The existing repository and commit history were retained; no force-push or history rewrite was used.

| Change | File |
| --- | --- |
| Added | `backend/models/workflow.py` |
| Added | `backend/services/analysis.py` |
| Added | `backend/tests/test_chat_conversation.py` |
| Added | `backend/tests/test_mcp_workflow.py` |
| Added | `docs/API.md` |
| Added | `docs/ARCHITECTURE.md` |
| Added | `docs/CHANGE_MANIFEST.md` |
| Added | `docs/PROJECT_AUDIT.md` |
| Added | `docs/PUBLISHING.md` |
| Added | `docs/RULE_COVERAGE.md` |
| Added | `docs/VERIFICATION.md` |
| Added | `frontend/src/components/CodeChat.tsx` |
| Added | `mcp_server/chat_facts.py` |
| Added | `mcp_server/code_context.py` |
| Added | `mcp_server/conversation.py` |
| Added | `requirements-dev.txt` |
| Added | `scripts/verify_chat_relevance.py` |
| Added | `start.cmd` |
| Added | `start.ps1` |
| Removed | `backend/report/generator.py` |
| Removed | `frontend/public/icons.svg` |
| Removed | `frontend/src/assets/hero.png` |
| Removed | `frontend/src/assets/react.svg` |
| Removed | `frontend/src/assets/vite.svg` |
| Removed | `mcp_server/prompts.py` |
| Removed | `scripts/benchmark_performance.py` |
| Modified | `.gitignore` |
| Modified | `README.md` |
| Modified | `backend/api/main.py` |
| Modified | `backend/mcp/client.py` |
| Modified | `backend/models/violation.py` |
| Modified | `backend/rules/rule_10_3.py` |
| Modified | `backend/rules/rule_12_1.py` |
| Modified | `backend/rules/rule_14_4.py` |
| Modified | `backend/rules/rule_16_3.py` |
| Modified | `backend/rules/rule_16_4.py` |
| Modified | `backend/rules/rule_2_2.py` |
| Modified | `backend/rules/rule_2_7.py` |
| Modified | `backend/rules/rule_7_1.py` |
| Modified | `backend/rules/rule_8_4.py` |
| Modified | `backend/rules/rule_8_7.py` |
| Modified | `backend/services/llm.py` |
| Modified | `backend/services/parser.py` |
| Modified | `backend/services/patch.py` |
| Modified | `backend/services/patch_engine.py` |
| Modified | `backend/tests/test_bulk_accept_regression.py` |
| Modified | `backend/tests/test_e2e_stress.py` |
| Modified | `backend/tests/test_metrics_consistency.py` |
| Modified | `backend/tests/test_patch_engine.py` |
| Modified | `backend/tests/test_rule_verification.py` |
| Modified | `backend/tests/test_rules.py` |
| Modified | `backend/tests/validate_750_file.py` |
| Modified | `frontend/index.html` |
| Modified | `frontend/package-lock.json` |
| Modified | `frontend/package.json` |
| Modified | `frontend/src/App.tsx` |
| Modified | `frontend/src/components/Analysis.tsx` |
| Modified | `frontend/src/components/BulkActionModal.tsx` |
| Modified | `frontend/src/components/Dashboard.tsx` |
| Modified | `frontend/src/components/Reports.tsx` |
| Modified | `frontend/src/components/Violations.tsx` |
| Modified | `frontend/src/context/AppContext.tsx` |
| Modified | `frontend/src/index.css` |
| Modified | `frontend/src/main.tsx` |
| Modified | `frontend/src/types/index.ts` |
| Modified | `mcp_server/ai_provider.py` |
| Modified | `mcp_server/prompt_manager.py` |
| Modified | `mcp_server/prompts/code_qa.md` |
| Modified | `mcp_server/prompts/misra_explanation.md` |
| Modified | `mcp_server/prompts/patch_review.md` |
| Modified | `mcp_server/server.py` |
| Modified | `requirements.txt` |
| Modified | `scripts/run_full_validation_suite.py` |
| Modified | `scripts/test_red_team_edge_cases.py` |
| Modified | `scripts/verify_browser_walkthrough.py` |
| Modified | `scripts/verify_demo_suite.py` |

## Local-only files

`PROJECT_COMPLETE_IMPLEMENTATION_DOCUMENTATION.md` was synchronized but remains ignored. Its previous text was preserved in `.cache/audit/original-implementation-guide.md`. Audit logs, isolated installs, coverage, browser captures and launcher state under `.cache/`, plus generated `frontend/dist/`, are excluded from publication.

The private-guide exclusion predates this audit. Runtime/dev dependencies, tests and public docs are included; there is no `.env.example` because the application has no user-configured environment-file contract.

Regenerate the comparison if files or the remote baseline change: `git diff --name-status origin/main` plus `git ls-files --others --exclude-standard`.
