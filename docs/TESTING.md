# Testing

Run commands from the repository root. The Python suite uses the development requirements; install them into the project virtual environment first.

## Install test dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
```

## Automated checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend audit
```

The pytest suite includes parser/rule checks, patch-engine validation, MCP workflows, chat behavior, metric consistency and stress cases. The frontend lint and production build are separate checks. Lint/build warnings, if any, should be reviewed rather than treated as proof of full correctness.

## Optional integration checks

Some scripts require the local backend at `http://127.0.0.1:8000`, Ollama with `tinyllama:latest`, and/or a browser installation for Playwright. Start the required services before running them.

```powershell
.\.venv\Scripts\python.exe scripts\run_full_validation_suite.py
.\.venv\Scripts\python.exe scripts\verify_demo_suite.py
.\.venv\Scripts\python.exe scripts\verify_red_team_edge_cases.py
.\.venv\Scripts\python.exe scripts\verify_chat_relevance.py
.\.venv\Scripts\python.exe scripts\verify_browser_walkthrough.py
```

The standalone 750-finding workload can be run with:

```powershell
.\.venv\Scripts\python.exe backend\tests\validate_750_file.py
```

## Interpreting results

Passing tests show that the exercised cases passed in the environment used. They do not establish complete MISRA C:2012 coverage, certified safety, behavioral equivalence, target-compiler compatibility, or production readiness. The analyzer implements ten partial rule visitors; see [Rule coverage](RULE_COVERAGE.md) for their exact boundaries.
