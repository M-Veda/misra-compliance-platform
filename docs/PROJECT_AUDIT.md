# Project audit and repository comparison

Audit date: **2026-12-06**. Current source and executed checks are authoritative; older README claims were not accepted as implementation evidence.

## Actual implementation

| Area | Status | Evidence / qualification |
| --- | --- | --- |
| Local upload, review, diff, re-analysis and export workflow | Implemented and exercised | FastAPI routes, React components, API/browser checks |
| MISRA detection | Partial | Ten registered AST visitors; seven Required, three Advisory, no Mandatory; see [coverage](RULE_COVERAGE.md) |
| Automatic remediation | Partial | Builders exist for all ten rules, with conservative pattern limits and post-edit validation; unsupported cases require manual review |
| MCP integration | Implemented and exercised | Official SDK stdio client/subprocess, discovery and 11 registered tools |
| AI explanations/chat/review | Implemented, quality-limited | Local TinyLlama and factual/evidence routing; selected conversation tests pass, arbitrary-question correctness unproven |
| Compliance Reports | Implemented in-page summary | Baseline/current counts, categories, rules and review outcomes; no downloadable PDF |
| Folder mode | Implemented per-file workflow | Relative paths and independent working state; not whole-program analysis |
| Host compiler checking | Optional | GCC/Clang C99 syntax checks when installed; no target compiler/build integration |
| Database/persistence | Unimplemented | Pydantic schemas only; no ORM/migrations, saved sessions or durable audit log |
| Production/multi-user security | Unimplemented | No authentication, rate limiting, TLS/deployment configuration or accounts |
| Full MISRA coverage/certification | Unimplemented | No evidence of all-rule support or qualification |
| Future work | Planned only in documentation | Build context, better type modeling, broader validated coverage, persistence and AI evaluation |

Architecture, APIs and per-rule limitations are detailed in [ARCHITECTURE.md](ARCHITECTURE.md), [API.md](API.md) and [RULE_COVERAGE.md](RULE_COVERAGE.md). No feature is classified as complete merely because a file or interface exists.

## Documentation synchronization

- Rebuilt `README.md` around verified behavior, prerequisites, actual commands/configuration, coverage and limitations. Removed machine-specific setup paths and the broken public link to an ignored private guide.
- Added focused public architecture, API, rule-coverage, verification, audit, publishing and manifest documents. They distinguish static analysis, AI advice, host syntax validation and standards compliance.
- Kept the existing private implementation guide ignored; synchronized it to point to the public evidence instead of retaining competing historical test totals. Its previous local text was retained in ignored audit storage.
- Reviewed all three prompt Markdown files. They contain runtime prompt text, not user instructions; they are not feature documentation. Documented which template is actually used and which builders remain compatibility helpers.
- Corrected source comments/UI catalog descriptions about type conversions, unused expressions, linkage, switch termination, offsets, counts and test claims.

## Corrections made during this audit

- Separated development/test dependencies into `requirements-dev.txt`; runtime requirements no longer directly request pytest/httpx as application dependencies.
- Removed unused frontend dependencies Axios, clsx and tailwind-merge after checking imports. Updated the lockfile, Monaco and vulnerable transitive packages; added the targeted DOMPurify override. The final frontend install, build and browser workflow passed.
- Removed unused `window.__appContext` debug exposure and its effects; changed the page title and analysis wording to describe the actual tool.
- Corrected the Python metrics helper and fixtures to match unresolved skipped/rejected findings and explicit acceptance counts. It now uses the actual analysis service and no longer asserts an invalid partition equation.
- Extended `.gitignore` for local environment/credential files and coverage artifacts. The app has no `.env` loader or required user secrets, so no fictitious configuration example was added.
- Preserved the existing MIT license. No licensing decision was invented.

Earlier uncommitted implementation changes were already present when this audit began. They include the reworked chat/remediation workflows, summary page, removed PDF generation and launcher. They are part of the publication diff, but are not presented as newly implemented by this audit. The [exact manifest](CHANGE_MANIFEST.md) lists the full remote-to-working-tree change set.

## Existing GitHub repository

Repository: [M-Veda/misra-compliance-platform](https://github.com/M-Veda/misra-compliance-platform).

At the start of the 2026-12-06 audit, Git remote inspection showed a public repository with default branch `main`; the pre-publication `main` and local starting commit both pointed to `bcd3130c0b445fa360ff68249db60de8bd1fb64b` (zero ahead/behind). The repository had no tags at that time.

Publication was subsequently completed:

- [Pull Request #1](https://github.com/M-Veda/misra-compliance-platform/pull/1) was merged into `main`.
- Merge commit: `966012b5b3880460da52865b353a9a1eee9dd952`.
- The public repository and its existing commit history were retained; no force-push or history rewrite was used.
- The publication branch was `codex/repository-readiness-20261206`.
- The merge preserved the existing MIT `LICENSE`.

The remote has the same broad frontend/backend/MCP/scripts layout but older implementation and documentation. Its README describes PDF reporting, React 18, fewer MCP tools, centralized-only prompts, unsupported safety/enterprise claims and a counter equation that no longer matches current behavior. The current implementation uses React 19, eleven MCP tools, an in-page summary and overlapping decision/remaining counts.

Publication will add workflow/analysis/conversation modules, tests, launchers and public documentation; update API/parser/rule/patch/frontend code and dependencies; and remove the old PDF generator, obsolete prompt facade/benchmark and unused starter images/icons. The removed PDF workflow was an earlier explicit product decision, not an audit-time removal of requested functionality. Historical versions remain in Git.

## Readiness and remaining limitations

Executed verification is recorded in [VERIFICATION.md](VERIFICATION.md). Dependency installation, build, Python tests and representative live workflows passed. Warnings remain for bundle size and Fast Refresh; Python dependencies are not fully locked. AI reliability, complete rule coverage, real build/target context, durable storage and production security remain unsupported or partial.

Publication is complete: the audited change set is present on `main` through merge commit `966012b5b3880460da52865b353a9a1eee9dd952`. The original secret scan was heuristic, not a guarantee. See [PUBLISHING.md](PUBLISHING.md) for the publication record and safe procedure for future changes.

The published manifest contains **19 added, 50 modified and 7 removed files** relative to the audited pre-publication commit. The original staging dry run passed without modifying the index before publication. Relative documentation links resolved, and the heuristic scan found no secret-pattern matches in 96 publication candidates or 340 history blobs. Generated artifacts, local environments and private documentation were excluded from that publication.
