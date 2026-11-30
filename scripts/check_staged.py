"""Validate staged files in an index snapshot without modifying the index."""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = Path(sys.executable)
GIT = shutil.which("git")
LOG = logging.getLogger(__name__)


def git(*args: str) -> bytes:
    """Run Git against the owning checkout."""
    if GIT is None:
        msg = "git is required"
        raise RuntimeError(msg)
    return subprocess.check_output([GIT, *args], cwd=ROOT)


def check(command: list[str], cwd: Path) -> bool:
    """Report a checker's status without editing index content."""
    message = f"Running {' '.join(command)}"
    LOG.info(message)
    return subprocess.run(command, cwd=cwd, check=False).returncode == 0


def content_checks(snapshot: Path, paths: list[Path]) -> bool:
    """Check the original hook's non-mutating file safeguards."""
    failed = False
    for path in paths:
        contents = (snapshot / path).read_bytes()
        problems = []
        if len(contents) > 500 * 1024:
            problems.append("file exceeds 500 KiB")
        if re.search(rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----", contents):
            problems.append("possible private key")
        if re.search(rb"^(?:<<<<<<< |=======\s*$|>>>>>>> )", contents, re.MULTILINE):
            problems.append("merge marker")
        if any(
            line.rstrip(b"\r\n").endswith((b" ", b"\t"))
            for line in contents.splitlines(keepends=True)
        ):
            problems.append("trailing whitespace")
        if path.suffix == ".ado" and not re.search(
            rb"^\s*version\s+\d+", contents, re.MULTILINE
        ):
            problems.append("missing Stata version statement")
        for problem in problems:
            message = f"{path}: {problem}"
            LOG.error(message)
            failed = True
    return failed


def tool_checks(snapshot: Path, paths: list[Path]) -> bool:
    """Run locked local checkers only on applicable changed paths."""

    def files(suffixes: tuple[str, ...]) -> list[str]:
        return [str(path) for path in paths if path.suffix in suffixes]

    python = files((".py", ".pyi"))
    package = [path for path in python if path.startswith("src/statatest/")]
    commands: list[list[str]] = []
    if python:
        commands.extend(
            (
                [str(PYTHON.with_name("ruff")), "check", "--no-fix", "--", *python],
                [str(PYTHON.with_name("ruff")), "format", "--check", "--", *python],
            )
        )
    if package:
        commands.append(
            [
                str(PYTHON.with_name("ty")),
                "check",
                "--python",
                str(PYTHON),
                "--",
                *package,
            ],
        )
    results = [check(command, snapshot) for command in commands]
    return not all(results)


def snapshot_paths(paths: list[Path]) -> list[Path]:
    """Select changed blobs and only the supporting inputs their tools read."""
    selected = set(paths)
    suffixes = {path.suffix for path in paths}
    if suffixes & {".py", ".pyi"}:
        selected.add(Path("pyproject.toml"))
    if any(
        str(path).startswith("src/statatest/") and path.suffix in (".py", ".pyi")
        for path in paths
    ):
        # ty follows imports using the file versions in the index.
        names = git("ls-files", "--cached", "-z", "--", "src/statatest")
        selected.update(
            path
            for name in names.split(b"\0")
            if name and (path := Path(os.fsdecode(name))).suffix in (".py", ".pyi")
        )
    # Configs may have been deleted in this commit; checkout-index only accepts
    # paths that still have an index entry.
    names = git(
        "ls-files",
        "--cached",
        "-z",
        "--",
        *(f":(literal){p}" for p in sorted(selected)),
    )
    return [Path(os.fsdecode(name)) for name in names.split(b"\0") if name]


def materialize(snapshot: Path, paths: list[Path]) -> None:
    """Export selected index blobs without consulting or changing worktree files."""
    if not paths:
        return
    if GIT is None:
        msg = "git is required"
        raise RuntimeError(msg)
    subprocess.run(
        [GIT, "checkout-index", "-z", "--stdin", f"--prefix={snapshot}/"],
        input=b"\0".join(os.fsencode(path) for path in paths) + b"\0",
        cwd=ROOT,
        check=True,
    )


def main() -> int:
    """Check only applicable staged content in a scoped index snapshot."""
    names = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR")
    paths = [Path(os.fsdecode(name)) for name in names.split(b"\0") if name]
    if not paths:
        LOG.info("No applicable staged files")
        return 0
    with tempfile.TemporaryDirectory(prefix="statatest-index-") as directory:
        snapshot = Path(directory)
        materialize(snapshot, snapshot_paths(paths))
        paths = [
            path
            for path in paths
            if not (snapshot / path).is_symlink() and (snapshot / path).is_file()
        ]
        content_failed = content_checks(snapshot, paths)
        tools_failed = tool_checks(snapshot, paths)
        return int(content_failed or tools_failed)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    sys.exit(main())
