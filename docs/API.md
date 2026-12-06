# HTTP API and MCP tools

Routes are defined in `backend/api/main.py`; schemas in `backend/models/workflow.py` and `backend/models/violation.py`. The running `/docs` and `/openapi.json` provide exact schemas. Base URL: `http://127.0.0.1:8000`. No authentication is implemented.

| Route | Input | Behavior |
| --- | --- | --- |
| `GET /api/rules` | None | Registry metadata and count (10) |
| `GET /api/agent-status` | None | MCP/tools/protocol, parser, Ollama and installed-model availability |
| `POST /api/upload` | Multipart `file`, optional `relative_path` | Decode/analyze `.c`, up to 10 MiB per upload |
| `POST /api/explain` | `source_code`, `violation`, optional `lineage` | Validate evidence and return short finding/fix explanation |
| `POST /api/chat` | `question`, `source_code`; optional `file_name`, `history`, `selected_rule`, `violations` | Factual/source/general conversation; return `answer` |
| `POST /api/review-patch` | `original_code`, `patched_code`, `rule_number` | Advisory AI feedback, risks and checks; no patch application |
| `POST /api/preview-patch` | Patch request below | Current proposal or no-patch reason; no persistence |
| `POST /api/apply-patch` | Patch request below | Apply/validate Accept or Manual; preserve source for Reject/Skip |
| `POST /api/apply-patches` | `source_code`, `violations`; optional `external_symbols`, `lineage` | Supported non-overlapping edits, counts, conflicts, analysis and receipt |
| `POST /api/verify` | `source_code`, `original_code`; optional `file_name`, `lineage` | Baseline/final analyses, introduced diagnostics and verification result |
| `POST /api/download-zip` | `folder_name`, `files: [{file_name, corrected_code}]` | In-memory ZIP with checked relative paths and `_fixed.c` filenames |

There are **11 application HTTP routes**, plus FastAPI documentation/OpenAPI routes. No PDF/report-generation, database, login or saved-project endpoints exist. ZIP accepts `folder_name` but currently names its response `corrected_sources.zip`.

## Contracts and errors

A patch request contains the complete current `source_code`, the full analyzer-returned `violation`, `decision` (`Accept`, `Reject`, `Skip` or `Manual`), optional `manual_code`, `external_symbols` and `lineage`. Manual uses the complete candidate source. Preserve earlier receipts as `lineage`; do not fabricate findings. Backend restarts invalidate old receipts.

Analysis results include `success`, `parse_valid`, `analysis_complete`, `source_digest`, `rules_executed`, `rule_failures`, `limitations`, `compiler_status`, findings and score. HTTP 200 alone does not imply successful complete analysis. Preview metadata is not evidence that a full compiler check ran. Apply results include the modified source, changed flag, operation counts, conflicts, applied IDs and verification data.

Chat history supports up to eight messages, each at most 1600 characters. Generated responses are bounded; factual routes use current runtime evidence. Some chat routes can respond without model inference.

- Upload extension/encoding errors: 400; upload size: 413.
- Invalid schemas, archive names and stale evidence: typically 422.
- Required MCP/model unavailable: 503; other tool failures can return 500.
- Parse/analysis failures may be structured HTTP 200 results with failure/incomplete flags.
- Chat can return a brief inability/clarification response instead of an HTTP error.

The upload byte limit is not a universal HTTP-body limit; JSON schemas differ. There is no rate limiter or production request-hardening layer.

## Examples (PowerShell, repository root)

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/rules
Invoke-RestMethod http://127.0.0.1:8000/api/agent-status
curl.exe -F "file=@perf_test/small.c" http://127.0.0.1:8000/api/upload
$source = Get-Content -Raw perf_test/small.c
$body = @{ question = 'How many findings are detected?'; source_code = $source; file_name = 'small.c' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/chat -ContentType 'application/json' -Body $body
```

## MCP registry

The stdio server exposes 11 tools: `get_supported_rules`, `parse_source`, `analyze_source`, `verify_source`, `explain_violation`, `answer_code_question`, `review_patch`, `preview_patch`, `apply_patch`, `apply_bulk_patches`, `get_agent_status`.

Most HTTP handlers delegate through MCP. ZIP packaging stays in FastAPI; `parse_source` has no dedicated HTTP route. The official SDK session validates tool discovery; no fabricated successful MCP fallback is used.
