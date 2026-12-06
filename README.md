# MISRA C:2012 Review Platform

A local C source review application with deterministic checks for **10 selected MISRA C:2012 rules**, proposed edits, human review and optional TinyLlama assistance. It is a development aid, not a complete MISRA compliance checker or a certified safety tool.

## Purpose and implemented features

Reviewing C findings is difficult when diagnostics, source changes and review decisions are disconnected. This project connects analysis, finding review, proposed changes, re-analysis and a session summary.

- Single `.c` upload and browser folder selection, retaining relative paths. Folder analysis processes files independently.
- `pycparser` AST diagnostics with locations and evidence.
- Monaco original/proposed diff; individual/bulk acceptance, rejection, skipping and manual edits.
- Source-digest/range checks, overlap detection, post-edit analysis and optional host Clang/GCC syntax checking. Unsupported edits require manual review.
- Brief finding explanations and code conversation through local Ollama/TinyLlama. Counts and several other responses come directly from application facts.
- In-page **Compliance Reports**: initial/current counts, category/rule breakdowns and review decisions. **No PDF report generation.**
- Working-source `.c` and ZIP downloads. Uploaded originals are not overwritten.
- A Windows launcher for the backend, frontend and Ollama service.

## Technology and workflow

| Layer | Implementation |
| --- | --- |
| Interface | React 19, TypeScript 6, Vite 8, Tailwind CSS 4, Monaco, Recharts, Framer Motion, Lucide |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Tool boundary | Official MCP Python SDK `2.0.0`, local stdio subprocess, 11 tools |
| Analysis | Restricted preprocessing and ten `pycparser` AST visitors |
| Remediation | Deterministic edits, re-analysis, optional host C99 syntax checking |
| AI | Ollama HTTP API and `tinyllama:latest`; no cloud API key |
| Storage | Browser memory and downloaded sources; no database |

```text
React UI :5173 (working source and review decisions)
  -> FastAPI :8000
    -> MCP subprocess over stdio
      -> parser -> rule visitors -> patch validation
      -> Ollama :11434 / tinyllama:latest
```

The backend starts MCP automatically. Its SDK package version differs from the negotiated protocol version. Browser reload loses the session; download changes before closing. See [architecture](docs/ARCHITECTURE.md) and [API](docs/API.md).

## MISRA coverage

**10 implemented visitors: 7 Required and 3 Advisory; no Mandatory rules.** This is not all 143 rules. Every visitor covers only a subset of its rule, and automatic remediation is also partial.

| Rule | Classification | Implemented focus |
| --- | --- | --- |
| 2.2 | Required | Selected discarded, side-effect-free expressions |
| 2.7 | Advisory | Unused named function parameters |
| 7.1 | Required | Octal integer constants |
| 8.4 | Required | Preceding declarations for external function definitions |
| 8.7 | Advisory | Candidate file-local global objects; external use needs review |
| 10.3 | Required | Selected essential-type category/width mismatches |
| 12.1 | Advisory | Selected mixed-precedence expressions |
| 14.4 | Required | Selected non-Boolean controlling expressions |
| 16.3 | Required | Nonempty switch clauses without a final unconditional break |
| 16.4 | Required | Switch statements without their own default clause |

[Rule coverage](docs/RULE_COVERAGE.md) documents implementation and fix boundaries. A clean result establishes neither full coverage of these rules nor compliance with the wider standard. Fixtures for other rule numbers do not imply support.

## Prerequisites and installation

- Python **3.10+**, required by the pinned MCP SDK; audited with Python 3.14.
- Node.js **20.19+ on the 20.x line, or 22.12+**, compatible with Vite 8; audited with Node 24.16.0 and npm 11.13.0.
- Git and npm.
- [Ollama](https://ollama.com/) with `tinyllama:latest` for AI features and the combined launcher.
- Optional Clang/GCC on `PATH` for host C99 syntax validation; these are not the MISRA detection engine.
- Windows PowerShell 5+ for the launcher. Manual startup is possible elsewhere; this audit verified Windows only.

For a new checkout (skip cloning when already in the project):

```powershell
git clone https://github.com/M-Veda/misra-compliance-platform.git
cd misra-compliance-platform
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
ollama pull tinyllama:latest
```

Run subsequent commands from the repository root. On macOS/Linux use `.venv/bin/python` and `npm` in place of Windows paths. There are no database migrations.

### Configuration

The application **does not load `.env` files** and needs no user-configured environment variables or API keys. No placeholder `.env.example` is needed.

| Setting | Current value / location |
| --- | --- |
| Frontend API | `http://127.0.0.1:8000/api`, frontend source |
| UI | `http://127.0.0.1:5173`, launcher/Vite command |
| Ollama | `http://localhost:11434/api/chat`, `mcp_server/ai_provider.py` |
| Model | `tinyllama:latest`, AI provider |
| CORS | localhost and 127.0.0.1, ports 5173 and 4173, `backend/api/main.py` |
| Receipt signing | Internal `MISRA_RECEIPT_KEY`, generated by the backend and passed to MCP; do not save it to a file |

Changing ports requires matching changes to source/launcher/CORS; an environment file alone has no effect. The launcher stores logs and process ownership records in ignored `.cache/launcher/`.

## Run

After installation, on Windows:

```powershell
.\start.cmd
# Or start without opening a browser:
.\start.cmd -NoBrowser
# Stop only processes owned by this launcher:
.\start.cmd -Stop
```

The launcher prefers `.venv\Scripts\python.exe`, otherwise Python on `PATH`. It starts missing services, reuses compatible running services and checks readiness. It does not install dependencies or download models. Closing the terminal does not stop its background processes.

`-Stop` uses process-tree termination, not application-level graceful shutdown. Services started elsewhere remain running, including a pre-existing Ollama service. Inspect loaded models with `ollama ps`; unload TinyLlama with `ollama stop tinyllama:latest` when desired. Downloaded model files are retained.

To run separately, use three terminals:

```powershell
# Terminal 1: only if Ollama is not already serving
ollama serve
```

```powershell
# Terminal 2, repository root
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 3, repository root
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open [the local UI](http://127.0.0.1:5173) or [API documentation](http://127.0.0.1:8000/docs). No separate MCP command is needed. With manual startup, deterministic analysis can operate without the model; AI-dependent operations report unavailability.

## Usage

1. In **Analysis Engine**, upload a `.c` file or select a folder. Examples are in `perf_test/`. Check parse/incomplete-analysis errors before interpreting results.
2. In **Violations Review**, inspect the finding and diff. Accept a supported proposal, reject/skip it, or use Manual Fix. Ask AI explains the selected finding; Ask about code opens conversation.
3. Re-analyze the working source. Rejected/skipped findings remain unresolved and visible.
4. Inspect **Generated Code** and download changes. Folder files keep separate working copies; ZIP export retains their relative paths.
5. Inspect **Compliance Reports** and its file/folder scope selector for counts and breakdowns.

“Remaining” counts current findings, including rejected/skipped items. Decision counts and remaining findings are not disjoint totals. The analyzer's `compliance_score` measures the proportion of the ten implemented rule IDs without findings; summary resolution progress compares initial/current finding counts. Neither measures full-standard compliance.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend audit
```

On 2026-12-06, **143 Python tests passed** in a clean dependency environment. Clean frontend installation, production build and live API/browser workflows passed; npm's final audit reported zero known vulnerabilities. Lint retains one Fast Refresh warning and the build reports a large-bundle warning. See [verification details](docs/VERIFICATION.md) for commands, scope and qualifications. Test count is not MISRA rule count.

## Limitations and future work

- Partial rule coverage; no certification, formal proof, deviation-management process or complete interprocedural analysis.
- Restricted preprocessing and modeled standard headers. Custom includes, conditional preprocessing, function-like macros and many production build configurations are unsupported. Folder mode is not a complete project build.
- Automatic fixes apply only to recognized patterns. Re-analysis/syntax checks do not prove behavioral equivalence. Review linkage/control-flow changes and compile for the actual target.
- TinyLlama can misunderstand questions and generate incorrect answers. Evidence checks cannot guarantee relevance or correctness for arbitrary questions.
- No database, accounts, durable history, authentication, rate limiting or production deployment setup. Keep services on loopback.
- Python dependencies mostly use lower bounds rather than a reproducible lock. Frontend dependencies use a lockfile. Browser smoke tests are not exhaustive UI coverage.
- Future work: broader validated rules, real build context, better target-type modeling, evaluated AI quality, persistent sessions and bundle-size reduction. These are not implemented features.

## Documentation

- [Architecture](docs/ARCHITECTURE.md), [rule coverage](docs/RULE_COVERAGE.md), [API](docs/API.md)
- [Verification results](docs/VERIFICATION.md), [project audit](docs/PROJECT_AUDIT.md)
- [Safe publication and GitHub metadata](docs/PUBLISHING.md), [exact change manifest](docs/CHANGE_MANIFEST.md)

## License

The existing [MIT License](LICENSE) is preserved. It does not grant rights to the MISRA standard itself or establish certification.
