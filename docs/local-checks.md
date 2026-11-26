# Local checks and hosted-service boundary

This branch removes repository GitHub Actions workflow files. It does not replace hosted review, publication, security, or status contexts with a scheduler. Install the local [prek](https://prek.j178.dev/) hook with `uvx --isolated prek install --hook-type pre-commit`; the ordinary commit runs file/security checks, Ruff lint and Python format **checks** (no `--fix`), and codespell. Markdown/YAML linters and formatters, the abandoned Stata source linter, mypy, actionlint, and commitlint are not part of the new checks. Built-in `check-yaml` parses YAML, not its style. Conventional Commit wording remains a human convention, not a tool gate.

The default Python environment is pinned to 3.12 by `.python-version`; `pyproject.toml` and `uv.lock` pin the package dependencies. Restore and run heavier checks explicitly:

```sh
uv sync --locked --extra dev --extra docs
uvx --isolated prek run --stage manual type-check --all-files
uvx --isolated prek run --stage manual python-tests --all-files
uvx --isolated prek run --stage manual docs-build --all-files
uvx --isolated prek run --stage manual bandit --all-files
```

`type-check` uses ty rather than mypy. The Python test hook produces local JUnit and coverage files; the docs hook runs `mkdocs build --strict` without deploying. Earlier CI exercised Python 3.11, 3.12, and 3.13 on Ubuntu; a local 3.12 run does **not** certify the other Python versions or Linux.

Stata integration is separate and never runs on commit. The former hosted environment used `dataeditors/stata18_5-mp:2025-02-26` and a repository secret `STATA_LIC_B64` to install a licensed Stata/MP 18.5. A local replicator must supply their own licensed Stata executable (the repository does not distribute a license) and run only **one Stata instance at a time**. With `stata-mp` available on PATH, the previous integration invocation was:

```sh
uv run --locked statatest -v -c -r lcov -j junit-stata.xml tests/stata/
```

This invocation is manual and may write only local reports; do not use it as an automatic hook. Verify the executable/license and applicable Stata version before making compatibility claims.

| Former hosted workflow or service | Local disposition |
| --- | --- |
| CI Python 3.11/3.12/3.13 test matrix, JUnit, coverage and Codecov uploads | Locked 3.12 manual tests with local reports only; other interpreters and upload are not reproduced. |
| CI weekly Stata integration (already disabled live) | Licensed, serial manual invocation only; no replacement schedule. |
| Lint: Ruff checks | Preserved as fast commit checks. |
| Lint: mypy, YAML and Markdown lint, actionlint, commitlint | Removed by request; ty is explicit manual type checking, YAML parsing remains. |
| Docs: strict MkDocs build and GitHub Pages deploy | Explicit local strict build; deployment removed. |
| Publish: build artifact and PyPI trusted publishing | No automatic replacement or package publication; `uv build` remains an explicit operator decision. |
| Claude comment/review workflows | Hosted review functionality removed; not represented as a local commit hook. |
| Dependabot and CodeQL default setup | GitHub-managed services, not removed by deleting workflow YAML; inspect their settings separately. |

Branch protection and required GitHub status contexts may still refer to removed jobs. The repository's reusable `action/action.yml` is a product interface, not a workflow to delete. No main merge, Pages deployment, release, or hosted security change is part of this branch.
