"""Validate staged files in an index snapshot without modifying the index."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv" / "bin"
NODE = ROOT / "node_modules" / ".bin"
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
    LOG.info("Running %s", " ".join(command))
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
            LOG.error("%s: %s", path, problem)
            failed = True
    return failed


def tool_checks(snapshot: Path, paths: list[Path]) -> bool:
    """Run locked local checkers only on applicable changed paths."""

    def files(suffixes: tuple[str, ...]) -> list[str]:
        return [str(path) for path in paths if path.suffix in suffixes]

    python = files((".py", ".pyi"))
    package = [path for path in python if path.startswith("src/statatest/")]
    yaml = files((".yml", ".yaml"))
    markdown = [path for path in files((".md",)) if path != "CHANGELOG.md"]
    configs = files((".json",))
    commands: list[list[str]] = []
    if python:
        commands.extend(
            (
                [str(VENV / "ruff"), "check", *python],
                [str(VENV / "ruff"), "format", "--check", *python],
            )
        )
    if package:
        commands.extend(
            (
                [str(VENV / "mypy"), "--strict", *package],
                [str(VENV / "ty"), "check", *package, "--python", str(VENV / "python")],
            )
        )
    if yaml:
        commands.append([str(VENV / "yamllint"), "-c", ".yamllint.yml", *yaml])
    if markdown:
        commands.append([str(NODE / "markdownlint-cli2"), *markdown])
    spell_files = [
        str(path) for path in paths if path.suffix not in (".ado", ".smcl", ".lock")
    ]
    if spell_files:
        commands.append([str(VENV / "codespell"), *spell_files])
    if package:
        commands.append([str(VENV / "bandit"), "-q", "-c", "pyproject.toml", *package])
    if configs:
        commands.append(["bun", "fmt", "--no-script", "--check", *configs])
    results = [check(command, snapshot) for command in commands]
    return not all(results)


def snapshot_paths(paths: list[Path]) -> list[Path]:
    """Select changed blobs and only the supporting inputs their tools read."""
    selected = set(paths)
    suffixes = {path.suffix for path in paths}
    if suffixes & {".py", ".pyi"}:
        selected.add(Path("pyproject.toml"))  # Ruff, mypy, ty and Bandit config
    if suffixes & {".yml", ".yaml"}:
        selected.add(Path(".yamllint.yml"))
    if ".md" in suffixes:
        selected.update((Path(".markdownlint.json"), Path(".markdownlintignore")))
    if any(str(path).startswith("src/statatest/") for path in paths):
        # Type checkers resolve imports across the package, including unstaged files.
        names = git("ls-files", "--cached", "-z", "--", "src/statatest")
        selected.update(
            path
            for name in names.split(b"\0")
            if name and (path := Path(name.decode())).suffix in (".py", ".pyi")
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
    return [Path(name.decode()) for name in names.split(b"\0") if name]


def materialize(snapshot: Path, paths: list[Path]) -> None:
    """Export selected index blobs without consulting or changing worktree files."""
    if not paths:
        return
    if GIT is None:
        msg = "git is required"
        raise RuntimeError(msg)
    subprocess.run(
        [GIT, "checkout-index", "-z", "--stdin", f"--prefix={snapshot}/"],
        input=b"\0".join(str(path).encode() for path in paths) + b"\0",
        cwd=ROOT,
        check=True,
    )


def main() -> int:
    """Check only applicable staged content in a scoped index snapshot."""
    names = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR")
    paths = [Path(name.decode()) for name in names.split(b"\0") if name]
    if not paths:
        LOG.info("No applicable staged files")
        return 0
    with tempfile.TemporaryDirectory(prefix="statatest-index-") as directory:
        snapshot = Path(directory)
        materialize(snapshot, snapshot_paths(paths))
        paths = [path for path in paths if (snapshot / path).is_file()]
        content_failed = content_checks(snapshot, paths)
        tools_failed = tool_checks(snapshot, paths)
        return int(content_failed or tools_failed)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    sys.exit(main())
