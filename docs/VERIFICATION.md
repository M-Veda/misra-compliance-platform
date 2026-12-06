# Verification record

Audit date: **2026-12-06**, Windows, Python **3.14.3**, Node **24.16.0**, npm **11.13.0**. Results describe this checkout and these commands, not guaranteed performance or exhaustive MISRA/AI correctness.

## Environment and installation

An isolated Python environment under ignored `.cache/audit/venv` was created and installed from `requirements-dev.txt` (which includes `requirements.txt`). `pip check` reported no broken requirements. The launcher and live backend were also exercised with this interpreter.

Resolved runtime versions included FastAPI 0.165.2, Uvicorn 0.55.0, pycparser 3.12, Pydantic 2.14.4, requests 2.34.2, python-multipart 0.0.34 and MCP SDK 2.0.0. Tests used pytest 9.2.0 and Playwright 1.65.3. These are observed versions, not new pins; most Python requirements remain lower bounds.

Final frontend manifests installed successfully with `npm ci` in an isolated directory. The production build used Vite 8.4.1 and TypeScript 6.0.3. Monaco is pinned to 0.58.0; its DOMPurify dependency is overridden to 3.5.1 because the upstream pinned version was flagged by npm audit. The override is recorded in `frontend/package.json` and the lockfile. Re-evaluate it when Monaco updates.

## Executed results

| Check | Result and scope |
| --- | --- |
| Python dependency installation and `pip check` | Passed in a fresh virtual environment |
| Final frontend `npm ci` | Passed in an isolated directory |
| Full pytest run | **143 passed**, no skipped tests in this run; 72.78 seconds observed |
| Live API validation script | Passed individual/bulk review, rule examples, summary/export inputs and supplied large demo |
| Demo suite | Passed `small.c`, `medium.c`, `large.c`; each supplied example had 10 findings and accepted 10 operations |
| Synthetic 750-finding validation | Passed: 500 operations applied, 250 findings remained; definition order preserved; GCC and Clang C99 syntax checks passed |
| Browser walkthrough with `--live-ai` | Passed Monaco selection/highlights, explanation, accept/reject/skip/manual, re-analysis, summaries, source download, independent folder state and ZIP paths; no captured browser console errors |
| Conversation regression | Passed 14 recorded questions, selected-rule isolation, social/correction turns, general pointer question and return to source counts; no captured browser errors |
| Malformed-input/stress script | All 7 tests passed, including oversized upload rejection, UTF-8 BOM input, archive path traversal rejection and 5,000 generated functions |
| Production frontend build | Passed; main JavaScript chunk approximately 3.54 MB before gzip, with a large-chunk warning |
| Frontend lint | Exit 0, one `react(only-export-components)` Fast Refresh warning in AppContext |
| Final `npm audit` | Zero known dependency vulnerabilities reported at audit time |
| Pre-publication checks | `git diff --check` and staging dry run passed before commit; the index was unchanged at that point; expected private/generated paths were ignored |
| GitHub publication | Pull Request #1 merged successfully into `main`; merge commit `966012b5b3880460da52865b353a9a1eee9dd952` verified from the branch reference and PR metadata |
| Documentation links | All relative links resolved across 12 project Markdown files, including the ignored local guide |
| Secret/path pattern scan | No matches in 96 publication candidates or 340 unique Git-history blobs; no personal Windows user paths in publication candidates |
| Final source/API checks | Authored Python files compile; live OpenAPI exposes 11 application routes, registry exposes 10 rules and MCP exposes 11 tools; model availability confirmed |

The synthetic stress case intentionally does not resolve all findings. It is not the supplied `perf_test/large.c`, and elapsed times from this machine are not product guarantees.

The coverage run used `--cov=backend --cov=mcp_server`. Its raw report includes test modules and does not measure separately running API/AI processes comprehensively. It must not be presented as overall application or MISRA-standard coverage. The Python metrics helper checks an expected contract, not execution of React; the separate browser walkthrough exercises actual UI behavior. There is no exhaustive frontend unit suite or CI configuration.

## Reproduce

From the repository root, after installation:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\start.cmd -NoBrowser
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/run_full_validation_suite.py
.\.venv\Scripts\python.exe scripts/verify_demo_suite.py
.\.venv\Scripts\python.exe backend/tests/validate_750_file.py
.\.venv\Scripts\python.exe scripts/test_red_team_edge_cases.py
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend audit
.\.venv\Scripts\python.exe scripts/verify_browser_walkthrough.py --live-ai --output .cache/browser-verification
.\.venv\Scripts\python.exe scripts/verify_chat_relevance.py
```

The live scripts require the backend; browser scripts require the frontend and, for live AI, Ollama/model availability. Some pytest HTTP integration checks skip when no backend is running. Browser scripts use installed Chrome on Windows when found; otherwise install Chromium with:

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
```

For coverage output (not required to run the app):

```powershell
.\.venv\Scripts\python.exe -m pytest -q --cov=backend --cov=mcp_server --cov-report=term
```

## Evidence and limits

Local logs, install reports, coverage output and screenshots are under ignored `.cache/audit/`; the conversation script also writes `.cache/chat-relevance/`. These generated artifacts are not publication files. Public source and commands are retained for reproduction.

The security review includes dependency auditing and a heuristic secret-pattern scan of publication candidates and Git-history blobs. It is not penetration testing or proof that all secrets/vulnerabilities have been found. No Python dependency vulnerability scanner was run; `pip check` checks compatibility, not security.

The live AI tests demonstrate the recorded examples only. No broad natural-language accuracy benchmark, safety certification, target embedded build, production deployment, database persistence or complete MISRA conformance test was executed.

A supplemental status probe timed out in the restricted execution context. It was repeated successfully with local network access before shutdown; it was not counted as a passing check on its first attempt. The final MCP protocol reported was `2025-11-25`, distinct from SDK package `2.0.0`.

Audit-owned backend/frontend processes were stopped after verification. Pre-existing Ollama was left running. Normal startup remains `start.cmd`; audit environments and generated evidence stay ignored.


## Publication follow-up

The source change set described in this verification record was published on 2026-12-06 through [Pull Request #1](https://github.com/M-Veda/misra-compliance-platform/pull/1). The merge commit is `966012b5b3880460da52865b353a9a1eee9dd952` on `main`.

A post-publication repository check found no GitHub Actions workflow runs and no configured public homepage. The repository therefore contains published source code, but this verification does not establish a live hosted deployment. The test and security results above remain scoped to the original audit environment and date; they are not a new test run of the later documentation-only correction commit. No CI pipeline, penetration test, Python dependency vulnerability scan, production hosting or full MISRA conformance certification is claimed.
