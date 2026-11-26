# Local quality and release boundary

The repository's own GitHub Actions workflows and checked-in Dependabot
version-update schedules have been removed on this branch. The former weekly
CI workflow is disabled remotely. No recurring update job is configured by this
tree; this change does not alter GitHub security alerts, publish a release,
change hosted security settings, or deploy Pages.
Install the local prerequisites once per checkout; do not run the hooks from an
unrestored environment:

```sh
uv python install 3.11 3.12 3.13
uv sync --locked --extra dev --extra docs
bun install --frozen-lockfile
uvx prek install --hook-command 'uvx --offline prek' --hook-type pre-commit --hook-type commit-msg
```

`.python-version` pins ordinary development to 3.12; `pyproject.toml` and
`uv.lock` pin the Python dependency resolution, while `package.json` and
`bun.lock` pin the local commitlint/Markdown tools. `prek` itself is installed
once through uvx. Hooks execute offline (`uv run --locked --no-sync --offline`)
and never update a lock, restage, rewrite, or download on commit. The pre-commit
hook checks the Git **index** snapshot, not working-tree files, and limits Ruff,
format, mypy, ty, yamllint, markdownlint, codespell, package Bandit,
JSON formatting and simple file safeguards to applicable
added/modified/renamed staged paths. It exports only those staged blobs plus
relevant indexed tool configuration; package changes also export indexed
`src/statatest/` imports for type checkers, never the whole repository. It skips deletions
and empty stages. The commit-msg hook uses repository-installed commitlint and
`.commitlintrc.yml`. Manual tests below deliberately cover the full corpus;
they do **not** run on each commit.

## Former job parity

- **Python unit 3.11–3.13 and coverage:** Run
  `uv run --python 3.11 --locked --extra dev pytest tests/ --cov=src/statatest`
  and repeat with `3.12` and `3.13`. This is manual, without Codecov upload,
  JUnit artifact or a hosted OS matrix.
- **Licensed Stata integration:** Run
  `uv run --locked --no-sync statatest -v -c -r lcov -j junit-stata.xml tests/stata/`
  on a licensed host with no other Stata job. There is no hosted container or
  Codecov upload. Configure `coverage.source` in `statatest.toml` if Stata
  source-line coverage is needed; otherwise the CLI warns and the LCOV file
  may contain no records.
- **Ruff, format, mypy, ty:** Staged hooks check changed index files. Full
  commands below remain manual before release.
- **yamllint, markdownlint, commitlint:** Staged YAML/Markdown and commit-msg
  checks replace file and current-message gates, not PR-wide commit history.
- **actionlint:** No workflow YAML remains in the proposed tree to lint.
- **MkDocs strict build:** Run `uv run --locked --no-sync mkdocs build --strict`.
  This does not deploy GitHub Pages.

Before release or review, run `uv run --locked --no-sync ruff check .`,
`uv run --locked --no-sync ruff format --check .`,
`uv run --locked --no-sync mypy src/statatest --strict`,
`uv run --locked --no-sync ty check src/statatest`, the three unit commands in
the table, the Stata command when licensed and idle, and the strict docs build.
Do not infer that a successful Python test exercises the Stata binary.

The verified local licensed binary is `stata-mp` (StataNow/MP 18.5, Apple
Silicon; revision 26 February 2025). The earlier hosted Stata image was
`dataeditors/stata18_5-mp:2025-02-26` with a separate license secret. Do not
copy a license into the repository. The two bundled integration `.do` files use
Stata built-ins and this repository's `.ado` files; no external SSC package is
required, so there is no external Stata package version to restore for these
tests. If tests later require external commands, record each exact installed
version (`which command` in Stata), source, and reproducible installation before
claiming a restorable Stata environment. The Python and Bun locked restores
above cover their actual external package versions.

The former `publish.yml` used hosted credentials for PyPI; publishing remains
out of scope and requires an explicit separate decision. `docs.yml` built and
deployed GitHub Pages; the local strict build replaces only its build gate, not
its deployment. Hosted Claude review, CodeQL, repository security settings
and other GitHub-level services are separate controls, not replaced by prek.
The checked-in Dependabot pip and Actions version-update schedules are removed;
this does not disable GitHub security alerts. Documentation under `docs/ci/`
shows **consumer** CI examples and does not establish a workflow for this
repository.
