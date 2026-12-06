# Safe publication procedure

Target: [M-Veda/misra-compliance-platform](https://github.com/M-Veda/misra-compliance-platform). Existing default branch: `main`. Local preparation branch: `codex/repository-readiness-20261206`.

## Completed publication

The procedure documented below was completed on 2026-12-06:

- Pre-publication baseline: `bcd3130c0b445fa360ff68249db60de8bd1fb64b`.
- Pull Request [#1](https://github.com/M-Veda/misra-compliance-platform/pull/1) was merged into `main`.
- Published merge commit: `966012b5b3880460da52865b353a9a1eee9dd952`.
- The existing repository history and MIT license were retained. No force-push or history rewrite was used.

The commands below are retained as a historical record of the safe review workflow and as guidance for future changes; they are not outstanding publication steps.

## Historical review and commit workflow

The following commands describe the review workflow used for this publication. The named branch has already been merged; do not repeat these commands for the completed change set. For future work, create a fresh branch from the latest `origin/main` rather than reusing the merged branch.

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

## Historical branch publication steps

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

These are recommendations, not a record of completed metadata edits. The GitHub About description and topics were not changed as part of PR #1. The current description should be reviewed against the wording above, and the `automotive` / `embedded-systems` topics should not imply validated production safety use. Avoid certification, full-standard coverage, production deployment or guaranteed AI accuracy claims.


## Current repository state

The repository's default branch is `main`. The completed publication is available at [the merge commit](https://github.com/M-Veda/misra-compliance-platform/commit/966012b5b3880460da52865b353a9a1eee9dd952). The earlier audit observed no GitHub Actions workflow runs and no live deployment configuration; publishing source code to GitHub did not deploy the application as a hosted service.
