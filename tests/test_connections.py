"""Where recslot can connect to: the promise of the Privacy Policy of the documentation."""

import ast
import re
from pathlib import Path

import recslot
from recslot import discord_bot
from recslot.gui import update
from recslot.notify import ALLOWED_HOSTS

SOURCE = Path(recslot.__file__).parent

# Modules that can reach another computer. ``urllib.parse`` only takes addresses apart.
NETWORK = {
    "aiohttp", "asyncio.streams", "ftplib", "http", "httpx", "imaplib", "poplib", "requests",
    "smtplib", "socket", "socketserver", "telnetlib", "urllib.request", "urllib3", "websockets",
    "xmlrpc",
}  # fmt: skip

# The Privacy Policy (docs/src/content/docs/**/privacy-policy.md) has a row for each of these.
CONNECTING = {"discord_bot.py", "gui/update.py", "notify.py"}


def imported(path: Path) -> set[str]:
    """Every module that a file imports, also inside functions."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {name.name for name in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found |= {node.module, *(f"{node.module}.{name.name}" for name in node.names)}
    return found


def connects(modules: set[str]) -> bool:
    return any(
        name == known or name.startswith(f"{known}.") for name in modules for known in NETWORK
    )


def test_only_known_files_connect() -> None:
    """Checks: the imports of every file of recslot.
    Expected: only the update check, the notifications and the bot can use the network.
    Notes: a new connection must be added to the Privacy Policy first, then here.
    """
    files = {path.relative_to(SOURCE).as_posix(): path for path in SOURCE.rglob("*.py")}
    assert {name for name, path in files.items() if connects(imported(path))} == CONNECTING


def test_addresses_are_github_and_discord() -> None:
    """Checks: the addresses in the code of the three parts that connect.
    Expected: GitHub for the update check, and Discord for the notifications and the bot.
    """
    assert update.RELEASES_URL.startswith("https://github.com/7rikazhexde/recslot/")
    assert discord_bot.API.startswith("https://discord.com/")
    assert discord_bot.GATEWAY.startswith("wss://gateway.discord.gg/")
    assert all(re.fullmatch(r"([a-z]+\.)?discord(app)?\.com", host) for host in ALLOWED_HOSTS)
