<div align="center">

# MISRA C:2012 Review Platform

**A local, human-in-the-loop workspace for reviewing C source against selected MISRA C:2012 rules.**

Inspect findings, understand diagnostics, review proposed edits, validate changes, and examine a session-level summary — with optional local AI assistance.

[![License: MIT](https://img.shields.io/github/license/M-Veda/misra-compliance-platform?style=flat-square)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![MCP](https://img.shields.io/badge/Tools-MCP-6E56CF?style=flat-square)

</div>

> **Scope notice:** This is a development and review aid, not a complete MISRA C:2012 checker, certified safety tool, or substitute for qualified engineering review. It currently implements ten **partial** rule visitors. See [Rule coverage and boundaries](docs/RULE_COVERAGE.md).

---

## At a glance

| | |
|---|---|
| **Purpose** | Local static-analysis workflow with human-reviewed remediation |
| **Rule coverage** | 10 partial visitors — 7 Required, 3 Advisory, 0 Mandatory |
| **Frontend** | React 19 · TypeScript 6 · Vite 8 |
| **Backend** | Python · FastAPI · Pydantic · Uvicorn |
| **Analysis** | Restricted C preprocessing · `pycparser` AST visitors |
| **Tool integration** | MCP Python SDK over a local stdio subprocess; 11 tools |
| **AI assistance** | Optional local Ollama provider using `tinyllama:latest` |
| **Persistence** | In-memory review state; download source files or ZIPs to keep work |

## Contents

- [What the platform does](#what-the-platform-does)
- [Review workflow](#review-workflow)
- [Implemented MISRA checks](#implemented-misra-checks)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Requirements](#requirements)
- [Installation](#installation)
- [Run the application](#run-the-application)
- [Using the platform](#using-the-platform)
- [HTTP API and MCP tools](#http-api-and-mcp-tools)
- [Testing](#testing)
- [Limitations and safety boundaries](#limitations-and-safety-boundaries)
- [Documentation](#documentation)
- [License](#license)

---

## What the platform does

The platform brings source analysis, diagnostic review, proposed code changes, re-analysis, and review summaries into one local application.

### Core capabilities

- **Single-file and folder analysis** — upload a `.c` file or select a folder containing C source files. Folder mode analyses files independently and retains their relative paths.
- **AST-based diagnostics** — run the registered rule visitors through a restricted preprocessing and parsing pipeline, with source locations and diagnostic evidence.
- **Finding review** — inspect findings, filter/select them, and navigate between findings.
- **Side-by-side patch review** — compare the original source with the proposed change in the Monaco editor.
- **Human-controlled decisions** — accept supported proposals, reject or skip findings, or edit the source through Manual Fix.
- **Validated patch application** — check source digests and ranges, detect overlapping edits, re-analyse the candidate, and optionally run a host Clang/GCC C99 syntax check when available.
- **Local AI assistance** — request a finding explanation, ask questions about the current code, or request advisory feedback on a proposed patch using Ollama/TinyLlama.
- **Compliance Reports** — inspect initial/current findings, review decisions, and rule/category breakdowns, with a file/folder scope selector.
- **Source export** — download the current working `.c` file or package folder-mode working files into a ZIP archive.

The application does **not** generate PDF reports. Uploaded originals are not overwritten; accepted/manual changes are held as working source until downloaded.

## Review workflow

1. **Load source** — upload a single C file or select a folder.
2. **Analyse** — inspect parser status, analysis completeness, findings, and source evidence.
3. **Review** — examine each diagnostic and its proposed diff. Use the automated proposal only when it is available and suitable.
4. **Decide** — accept, reject, skip, or provide a manual edit. AI explanations are advisory, not approval.
5. **Re-analyse** — the working source is checked again after changes; unsupported or conflicting edits remain for manual review.
6. **Inspect and export** — review the summary and download the updated source or ZIP.

**Important score semantics:** The analyzer's `compliance_score` is based only on the ten implemented rule IDs and is meaningful only for a complete run. It is not a MISRA compliance percentage. Summary resolution progress compares initial and current finding counts. Accepted/rejected/skipped/manual decisions and remaining findings are not mutually exclusive totals.

## Implemented MISRA checks

The current registry contains **10 rule visitors**:

| Rule | Classification | Implemented focus |
|---|---|---|
| 2.2 | Required | Selected discarded, side-effect-free expressions |
| 2.7 | Advisory | Unused named function parameters |
| 7.1 | Required | Octal integer constants |
| 8.4 | Required | Preceding declarations for external function definitions |
| 8.7 | Advisory | Candidate file-local global objects; external use requires review |
| 10.3 | Required | Selected essential-type category/width mismatches |
| 12.1 | Advisory | Selected mixed-precedence expressions |
| 14.4 | Required | Selected non-Boolean controlling expressions |
| 16.3 | Required | Nonempty switch clauses without a final unconditional break |
| 16.4 | Required | Switch statements without their own default clause |

These visitors are **partial implementations**. Detection and automated proposals cover selected patterns only; unsupported cases may be missed or require manual review. Fixtures for other rule numbers do not mean those rules are implemented.

For the detailed detection boundaries, proposal limits, parser restrictions, and unsupported cases, see [docs/RULE_COVERAGE.md](docs/RULE_COVERAGE.md).

## Architecture

```text
Browser
  React + TypeScript + Vite
  ├── Analysis Engine
  ├── Violations Review + Monaco diff
  ├── Generated Code
  └── Compliance Reports
          │ HTTP (local)
          ▼
FastAPI backend
  ├── Upload / API validation
  ├── MCP client (official Python SDK, stdio subprocess)
  │       ▼
  │    MCP server (11 tools)
  │       ├── Restricted preprocessing + pycparser
  │       ├── 10 registered rule visitors
  │       ├── Patch validation + re-analysis
  │       └── Ollama provider (optional AI assistance)
  └── ZIP packaging
```

### Main repository areas

| Path | Responsibility |
|---|---|
| `frontend/` | React application, review interface, editor, reports, and client-side state |
| `backend/api/` | FastAPI lifecycle, HTTP routes, uploads, and ZIP packaging |
| `backend/rules/` | Registered MISRA rule visitors |
| `backend/services/` | Parsing, analysis, AI orchestration, and patch handling |
| `backend/mcp/` | MCP stdio client and subprocess lifecycle |
| `mcp_server/` | MCP tool definitions, conversation handling, prompts, and Ollama provider |
| `backend/tests/` | Python tests and C test fixtures |
| `scripts/` | Validation, demo, browser, chat, and edge-case scripts |
| `perf_test/` | Small, medium, and large C sample inputs |
| `docs/` | API, architecture, rule-coverage, and testing documentation |

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript 6, Vite 8, Tailwind CSS 4 |
| Editor and visual UI | Monaco Editor, Recharts, Framer Motion, Lucide |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| C parsing | `pycparser` with restricted preprocessing |
| Tool protocol | Official MCP Python SDK `2.0.0`, local stdio subprocess |
| Local AI | Ollama HTTP API, `tinyllama:latest` |
| Optional syntax check | Host Clang or GCC C99 syntax check |
| Tests | pytest, HTTPX, Playwright, Oxlint, TypeScript/Vite build |

## Requirements

- **Python 3.10 or newer**
- **Node.js 20.19+ on the 20.x line, or 22.12+**
- npm and Git
- **Ollama** with `tinyllama:latest` for AI assistance and the combined Windows launcher
- Optional: Clang or GCC available on `PATH` for host C99 syntax checking
- Windows PowerShell 5+ for the supplied launcher scripts

The frontend and backend can be started separately on other platforms using the commands below. The supplied launcher is Windows-specific.

## Installation

Run from the repository root.

### 1. Clone the repository

```powershell
git clone https://github.com/M-Veda/misra-compliance-platform.git
cd misra-compliance-platform
```

### 2. Create a Python environment and install dependencies

**Windows PowerShell**

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux**

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

### 3. Install frontend dependencies

```bash
npm --prefix frontend ci
```

On Windows PowerShell, use `npm.cmd --prefix frontend ci` if the npm PowerShell shim is restricted.

### 4. Install the local model (AI features)

Install [Ollama](https://ollama.com/) and pull the configured model:

```bash
ollama pull tinyllama:latest
```

Static analysis does not depend on model inference. AI-dependent operations need Ollama and the model to be available.

## Run the application

### Windows — combined launcher

From the repository root:

```powershell
.\start.cmd
```

Useful options:

```powershell
# Start services without opening the browser
.\start.cmd -NoBrowser

# Stop only processes owned by this launcher
.\start.cmd -Stop
```

The launcher checks service readiness and reuses compatible services already running. It does not install Python/Node dependencies or download the model. Closing its terminal does not automatically stop background processes. The stop option uses process-tree termination rather than application-level graceful shutdown.

### Manual startup — all platforms

Start the services in separate terminals. The Ollama terminal is needed for AI functionality; skip it if an Ollama service is already running.

**Terminal 1 — Ollama**

```bash
ollama serve
```

**Terminal 2 — FastAPI backend**

Windows PowerShell:

```powershell
& .\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

macOS / Linux:

```bash
./.venv/bin/python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

**Terminal 3 — frontend**

```bash
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open:

- **Application:** http://127.0.0.1:5173
- **FastAPI Swagger UI:** http://127.0.0.1:8000/docs
- **OpenAPI schema:** http://127.0.0.1:8000/openapi.json

The backend starts the MCP server automatically; no separate MCP command is required. Without Ollama, deterministic analysis can still operate, while AI-dependent features report provider unavailability.

## Using the platform

### Analysis Engine
Upload a `.c` file or select a folder. Folder mode uploads C files individually and analyses each translation unit separately. Sample inputs are available in `perf_test/`.

### Violations Review
Inspect findings and source evidence, navigate between findings, and compare the original source with the proposed patch. Depending on the finding, use **Accept**, **Reject**, **Skip**, or **Manual Fix**. A proposal may be unavailable when the pattern is unsupported or unsafe to automate.

### AI assistance
Use the finding explanation for a selected diagnostic or ask a question about the current code. AI patch review is advisory: it does not authorize or apply a change by itself. Model responses can be incorrect and must be checked against source and engineering requirements.

### Generated Code
Inspect the current working source. Download a single `.c` file or, in folder mode, a ZIP containing the working files. The downloaded files are the user's persistence mechanism; the app does not keep a saved server-side project.

### Compliance Reports
Review baseline/current counts, resolution progress, decisions, and rule/category breakdowns. In folder mode, select an individual file or view the folder scope.

## HTTP API and MCP tools

The FastAPI application exposes **11 application routes**:

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/rules` | Registered rule metadata |
| `GET` | `/api/agent-status` | MCP, parser, Ollama, model, and tool status |
| `POST` | `/api/upload` | Upload and analyse a C source file |
| `POST` | `/api/explain` | Explain a finding using diagnostic evidence |
| `POST` | `/api/chat` | Ask a question about the source |
| `POST` | `/api/review-patch` | Advisory review of a proposed patch |
| `POST` | `/api/preview-patch` | Preview a patch proposal |
| `POST` | `/api/apply-patch` | Apply or validate one review decision |
| `POST` | `/api/apply-patches` | Apply a supported set of non-overlapping edits |
| `POST` | `/api/verify` | Compare baseline and resulting source analysis |
| `POST` | `/api/download-zip` | Package working source files into a ZIP |

FastAPI also provides its documentation and OpenAPI routes. The MCP server registers **11 tools** for rule discovery, parsing, analysis, verification, explanation, chat, patch review, preview, application, bulk application, and status. The complete request/response contracts are in [docs/API.md](docs/API.md).

## Testing

Install development/test dependencies:

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

**macOS / Linux**

```bash
./.venv/bin/python -m pip install -r requirements-dev.txt
```

Run the automated checks:

```powershell
& .\.venv\Scripts\python.exe -m pip check
& .\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend audit
```

On macOS/Linux, replace the Python executable path with `./.venv/bin/python` and use `npm` rather than `npm.cmd`.

Some scripts under `scripts/` are live integration checks and require the backend, Ollama/model, and/or a Playwright browser to be running. Follow [docs/TESTING.md](docs/TESTING.md) for their prerequisites and commands.

A passing test suite demonstrates only that the exercised cases passed in that environment. It does not establish complete MISRA coverage, certification, behavioral equivalence, target-toolchain compatibility, or production readiness.

## Limitations and safety boundaries

- **Partial standards coverage:** only ten selected rule visitors are implemented, and each covers selected patterns rather than the complete rule.
- **Restricted C preprocessing:** custom includes, conditional preprocessing, function-like macros, many production build configurations, and complete system headers are not supported.
- **Not whole-program analysis:** folder mode analyses translation units independently; external consumers and unuploaded dependencies may be unknown.
- **Fixes need engineering review:** automatic edits are pattern-limited. Re-analysis and optional host syntax checks do not prove semantic or behavioral equivalence.
- **AI is advisory:** TinyLlama may produce inaccurate or incomplete explanations. Verify all AI output independently.
- **Session state is temporary:** no database, accounts, durable review history, saved-project API, or server-side session store is implemented.
- **Local development configuration:** no authentication, authorization, rate limiting, TLS, or production hosting configuration is provided. The application is intended to run on loopback, not as an exposed public service.
- **Toolchain differences:** optional host Clang/GCC syntax checks do not replace compilation with the actual target compiler and build configuration.
- **No certification claim:** this project does not provide formal proof, deviation approval, safety qualification, or MISRA compliance certification.

## Documentation

- [Architecture and data lifecycle](docs/ARCHITECTURE.md)
- [HTTP API and MCP tools](docs/API.md)
- [Verified rule coverage and unsupported scope](docs/RULE_COVERAGE.md)
- [Testing instructions](docs/TESTING.md)

## License

This project is distributed under the [MIT License](LICENSE). The license does not grant rights to the MISRA standard itself, nor does it imply certification or endorsement.
