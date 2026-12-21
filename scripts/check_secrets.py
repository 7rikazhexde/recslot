"""Stop a commit that would publish a secret or personal data.

Run by prek on the files and the message of every commit, and in CI on every file.
A finding names the file, the line and the kind, never the value: CI logs are public.

A check cannot read a picture. Each picture and video must therefore be looked at, and its
hash recorded, before it can be committed:

    uv run python scripts/check_secrets.py --reviewed docs/src/assets/screenshots/gui-en.png

Words that only this PC should know (a private folder, say) go into .git/info/private-words,
one per line. That file is never committed.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import itertools
import json
import os
import re
import subprocess
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REVIEWED = ROOT / ".github" / "reviewed-media.json"
MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".webm", ".mkv", ".mov", ".ico", ".bmp"}

# Files of a recslot user or of this PC; none belongs in the repository.
PRIVATE_FILES = re.compile(
    r"(^|/)(config\.toml(\.bak)?|state\.json|stop\.request|\.env(\..+)?|\.pypirc"
    r"|worklog\.md|test-report\.md|[^/]+\.(log|pem|key|pfx))$",
    re.IGNORECASE,
)

SECRETS = {
    "Discord bot token": re.compile(rb"\b[MNO][\w-]{22,28}\.[\w-]{6,7}\.[\w-]{27,}"),
    "Discord webhook URL": re.compile(
        rb"discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d{17,20}/[\w-]{50,}"
    ),
    "PyPI token": re.compile(rb"\bpypi-[\w-]{50,}"),
    "GitHub token": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{50,})"),
    "private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
DISCORD_ID = re.compile(rb"(?<![\w.])\d{17,20}(?![\w.])")
USER_FOLDER = re.compile(rb"[A-Za-z]:[\\/]+Users[\\/]+([^\\/\s\"'`<>|:*?,;)\]]+)", re.IGNORECASE)

# Made up for the documentation and the tests.
EXAMPLE_USERS = {b"a", b"me", b"name", b"user", b"someone", b"someone2", b"public"}
EXAMPLE_USERS |= {b"recslot-test-home"}


def is_example_id(number: bytes) -> bool:
    """One digit repeated, or digits counting up or down."""
    steps = {(b - a) % 10 for a, b in itertools.pairwise(number)}
    return steps in ({0}, {1}, {9})


def private_words() -> list[bytes]:
    """What must not appear anywhere, known only on this PC."""
    words = []
    if not os.environ.get("CI"):
        user = getpass.getuser()
        if len(user) >= 4:
            words.append(user)
        found = subprocess.run(
            ["git", "rev-parse", "--git-path", "info/private-words"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        path = ROOT / found.stdout.strip()
        if path.exists():
            lines = path.read_text(encoding="utf-8").splitlines()
            words += [line.strip() for line in lines if line.strip()]
    return [word.lower().encode() for word in words]


def scan(data: bytes, words: Sequence[bytes] = ()) -> Iterator[tuple[int, str]]:
    """Yield (line, kind) for everything in data that must not be published."""
    binary = b"\0" in data
    for number, line in enumerate(data.split(b"\n"), start=1):
        for kind, pattern in SECRETS.items():
            if pattern.search(line):
                yield number, kind
        if any(user.lower() not in EXAMPLE_USERS for user in USER_FOLDER.findall(line)):
            yield number, "Windows user name in a path"
        if not binary and not all(map(is_example_id, DISCORD_ID.findall(line))):
            yield number, "number that looks like a Discord ID"
        # bytes.lower() changes ASCII only, as private_words() may not match other capitals.
        if any(word in line.lower() for word in words):
            yield number, "word that is private on this PC"


def load_reviewed() -> dict[str, str]:
    return json.loads(REVIEWED.read_text(encoding="utf-8")) if REVIEWED.exists() else {}


def check(path: Path, name: str, words: Sequence[bytes], reviewed: dict[str, str]) -> Iterator[str]:
    """Yield what is wrong with one file; name is its path in the repository."""
    if PRIVATE_FILES.search(name):
        yield f"{name}: a private file"
    data = path.read_bytes()
    if any(word in name.lower().encode() for word in words):
        yield "a file name has a word that is private on this PC"
    for line, kind in scan(data, words):
        yield f"{name}:{line}: {kind}"
    if path.suffix.lower() in MEDIA and reviewed.get(name) != hashlib.sha256(data).hexdigest():
        yield f"{name}: look at the whole picture or video, then record it with --reviewed"


def record(names: Sequence[str]) -> None:
    reviewed = load_reviewed()
    for name in names:
        path = (ROOT / name).resolve()
        key = path.relative_to(ROOT).as_posix()
        reviewed[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    kept = {key: value for key, value in sorted(reviewed.items()) if (ROOT / key).exists()}
    REVIEWED.write_text(json.dumps(kept, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--reviewed", action="store_true", help="record pictures you looked at")
    parser.add_argument("--message", action="store_true", help="the file is a commit message")
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)
    if args.reviewed:
        record(args.files)
        return 0

    words = private_words()
    problems: list[str] = []
    if args.message:
        for file in args.files:
            data = Path(file).read_bytes()
            problems += [f"commit message:{line}: {kind}" for line, kind in scan(data, words)]
    else:
        reviewed = load_reviewed()
        for file in args.files:
            path = Path(file)
            if path.is_file():
                name = path.resolve().relative_to(ROOT).as_posix()
                problems += check(path, name, words, reviewed)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
