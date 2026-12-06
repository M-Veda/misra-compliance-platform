# Testing

Run commands from the repository root. The Python suite uses the development requirements; install them into the project virtual environment first.

## Install test dependencies

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
& .\.venv\Scripts\python.exe -m pip check
```

**macOS / Linux**

```bash
./.venv/bin/python -m pip install -r requirements-dev.txt
./.venv/bin/python -m pip check
```

## Automated checks

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend audit
```

**macOS / Linux**

```bash
./.venv/bin/python -m pytest -q
npm --prefix frontend run lint
npm --prefix frontend run build
npm --prefix frontend audit
```

The pytest suite covers parser/rule checks, patch-engine validation, MCP workflows, chat behavior, metric consistency and local stress cases. The frontend lint and production build are separate checks. Review warnings rather than treating them as proof of full correctness.

## Optional integration checks

These scripts need the local backend at `http://127.0.0.1:8000`. AI-dependent checks also need Ollama with `tinyllama:latest`; the browser walkthrough requires Playwright and a browser installation. Start the required services before running them.

**Windows PowerShell**

```powershell
& .\.venv\Scripts\python.exe scripts\run_full_validation_suite.py
& .\.venv\Scripts\python.exe scripts\verify_demo_suite.py
& .\.venv\Scripts\python.exe scripts\verify_red_team_edge_cases.py
& .\.venv\Scripts\python.exe scripts\verify_chat_relevance.py
& .\.venv\Scripts\python.exe scripts\verify_browser_walkthrough.py
```

**macOS / Linux**

```bash
./.venv/bin/python scripts/run_full_validation_suite.py
./.venv/bin/python scripts/verify_demo_suite.py
./.venv/bin/python scripts/verify_red_team_edge_cases.py
./.venv/bin/python scripts/verify_chat_relevance.py
./.venv/bin/python scripts/verify_browser_walkthrough.py
```

The red-team script deliberately uses the `verify_*.py` name so it is not auto-collected by a normal `pytest` run that does not have the backend running.

The standalone 750-finding workload can be run with:

```powershell
& .\.venv\Scripts\python.exe backend\tests\validate_750_file.py
```

## Interpreting results

Passing tests show that the exercised cases passed in the environment used. They do not establish complete MISRA C:2012 coverage, certified safety, behavioral equivalence, target-compiler compatibility, or production readiness. The analyzer implements ten partial rule visitors; see [Rule coverage](RULE_COVERAGE.md) for their exact boundaries.
