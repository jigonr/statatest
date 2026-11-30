# Local quality gates

Python CI runs Ruff, ty, and pytest on pushes to `main` that affect Python
inputs. The Pages workflow and manual PyPI publishing remain separate. The
repository no longer schedules Dependabot version updates; this does not change
GitHub security alerts.

Restore the locked environment and install the local hook:

```sh
uv sync --locked --extra dev --extra docs
uvx prek install --hook-type pre-commit --hook-command 'uvx --offline prek'
```

The hook checks added, modified, and renamed files from the Git index, not from
the working tree. Ruff lints and checks formatting on staged Python files; ty
checks staged package modules and resolves imports from indexed package sources.
The hook also checks file size, possible private keys, conflict markers, trailing
whitespace, and Stata `version` statements in `.ado` files. It skips deletions
and does not download, rewrite, or restage anything.

Run the full checks before integration:

```sh
uv run --locked --no-sync ruff check .
uv run --locked --no-sync ruff format --check .
uv run --locked --no-sync ty check src/statatest scripts/check_staged.py
uv run --locked --no-sync pytest -q
uv run --locked --no-sync mkdocs build --strict
```

Licensed Stata integration is separate from Python CI. On an idle licensed
host, run `uv run --locked --no-sync statatest -v tests/stata/`.
