# Safe publication procedure

Target: [M-Veda/misra-compliance-platform](https://github.com/M-Veda/misra-compliance-platform). Existing default branch: `main`. Local preparation branch: `codex/repository-readiness-20261206`.

At audit time local HEAD and `origin/main` were both `bcd3130c0b445fa360ff68249db60de8bd1fb64b`. All publication changes are uncommitted; nothing has been pushed. No history rewrite is needed. The existing MIT license is retained.

## Review and commit

Run from the existing project root. This branch has already been created; do not initialize or clone over this checkout.

```powershell
git status --short
git remote get-url origin
git fetch origin
git switch codex/repository-readiness-20261206
git diff --check
git diff --stat origin/main
git ls-files --others --exclude-standard
git add -A
git diff --cached --check
git diff --cached --name-status
git diff --cached
```

Pause to inspect the staged content. Compare names with [CHANGE_MANIFEST.md](CHANGE_MANIFEST.md). Do not stage `.env` files, private keys, virtual environments, node_modules, `.cache`, generated downloads or private guides. The current `.gitignore` excludes these. To unstage an unexpected file without deleting it, use `git restore --staged -- path/to/file`.

After reviewing:

```powershell
git commit -m "Update MISRA review workflow and synchronize verified documentation"
git fetch origin
git merge origin/main
```

The merge is normally already up to date at the audited baseline. If the remote has new commits, it preserves them. If conflicts arise, resolve and test them before continuing; use `git merge --abort` to return to the pre-merge state if you cannot resolve them. Do not force-push or reset away either history. Re-run relevant checks after any merge changes and refresh the audit record/manifest if the scope changes.

## Publish the review branch

```powershell
git push -u origin codex/repository-readiness-20261206
git fetch origin
git rev-parse HEAD
git rev-parse origin/codex/repository-readiness-20261206
```

The final two hashes should match. Open the repository's Compare & pull request flow with base `main` and compare `codex/repository-readiness-20261206`; create a **draft pull request** and review it before merging. This keeps the same repository and its existing history. No destructive push or branch deletion is required.

Suggested PR title: **Update local review workflow and document verified MISRA coverage**.

Suggested description: “Update the existing platform with the current review, remediation, conversation and in-page summary workflows. Replace outdated coverage/setup/API claims with documentation of ten partial rule checks, local storage limitations and executed verification. Validation: 143 Python tests, clean installs, frontend build, live API/browser checks and dependency audit; see docs/VERIFICATION.md for scope and remaining warnings.”

## Recommended repository metadata

Description:

> Local C review platform with 10 partial MISRA C:2012 checks, validated patch workflows, and Ollama/TinyLlama assistance. React, FastAPI and MCP.

Relevant topics:

`misra-c`, `c`, `static-analysis`, `code-review`, `python`, `fastapi`, `react`, `typescript`, `pycparser`, `monaco-editor`, `mcp`, `ollama`, `tinyllama`.

These are recommendations only; the GitHub About description/topics have not been changed. Avoid certification, full-standard coverage, production deployment or guaranteed AI accuracy claims.
