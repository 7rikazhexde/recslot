"""Discord notifications through an incoming webhook.

The webhook URL is a secret: anyone who has it can post to the channel. It is
read from the environment or from the user's config file (outside the
project), is never written to logs, and is shown masked wherever it appears.
"""

import json
import queue
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol
from urllib.parse import urlsplit

from recslot import __version__
from recslot.home import hide_home
from recslot.i18n import t
from recslot.tls import tls_context

ENV_WEBHOOK_URL = "RECSLOT_DISCORD_WEBHOOK_URL"
DEFAULT_USERNAME = "recslot notify bot"
EVENT_KINDS = ("start", "complete", "warn", "error")
DEFAULT_EVENTS = frozenset({"start", "complete"})
ALLOWED_HOSTS = {"discord.com", "discordapp.com", "ptb.discord.com", "canary.discord.com"}
WEBHOOK_PATH = "/api/webhooks/"
SEND_TIMEOUT = 5.0
MAX_RETRY_WAIT = 10.0
# Waits before sending again after a network error (no connection, a timeout).
NETWORK_RETRY_WAITS = (2.0, 5.0)
COLORS = {"start": 0x43A047, "complete": 0x1E88E5, "warn": 0xFB8C00, "error": 0xE53935}


class NotifyError(Exception):
    pass


def validate_webhook_url(url: str) -> None:
    """Accept only Discord webhook URLs, so a typo cannot post somewhere else."""
    parts = urlsplit(url)
    pieces = parts.path[len(WEBHOOK_PATH) :].strip("/").split("/")
    if (
        parts.scheme != "https"
        or parts.hostname not in ALLOWED_HOSTS
        or not parts.path.startswith(WEBHOOK_PATH)
        or len(pieces) != 2
        or not all(pieces)
    ):
        raise ValueError(t("error.notify.webhook_url", url=mask_webhook_url(url)))


def mask_webhook_url(url: str) -> str:
    """Hide the webhook id and token so the URL can be shown safely.

    Not even part of the id is shown: it identifies the channel's webhook.
    """
    parts = urlsplit(url)
    if parts.path.startswith(WEBHOOK_PATH):
        return f"{parts.scheme}://{parts.hostname}{WEBHOOK_PATH}****/****"
    host = parts.hostname or "?"
    return f"{parts.scheme or '?'}://{host}/****"


@dataclass(frozen=True)
class DiscordSettings:
    webhook_url: str
    username: str = DEFAULT_USERNAME
    events: frozenset[str] = DEFAULT_EVENTS
    mention: str = ""

    @property
    def masked_url(self) -> str:
        return mask_webhook_url(self.webhook_url)

    def __repr__(self) -> str:  # keep the secret out of tracebacks and debug output
        return (
            f"DiscordSettings(webhook_url={self.masked_url!r}, username={self.username!r}, "
            f"events={sorted(self.events)!r}, mention={self.mention!r})"
        )

    @property
    def event_list(self) -> str:
        return ", ".join(kind for kind in EVENT_KINDS if kind in self.events)

    def describe(self) -> str:
        return f"Discord {self.masked_url} (events: {self.event_list})"


@dataclass(frozen=True)
class Notification:
    kind: str  # one of EVENT_KINDS
    title: str
    fields: tuple[tuple[str, str], ...] = ()
    description: str = ""
    timestamp: datetime | None = None
    # Also sent when one of these events is chosen: a run that could not start
    # or stop is reported to whoever wanted to hear about the start or the end.
    also_for: frozenset[str] = frozenset()

    def wanted(self, events: frozenset[str]) -> bool:
        return self.kind in events or bool(self.also_for & events)


def build_payload(settings: DiscordSettings, notification: Notification) -> dict[str, object]:
    fields = [(name, hide_home(value)) for name, value in notification.fields]
    embed: dict[str, object] = {
        "title": notification.title,
        "color": COLORS.get(notification.kind, 0x757575),
        "fields": [
            {"name": name, "value": value or "-", "inline": len(value) <= 40}
            for name, value in fields
        ],
        "footer": {"text": f"recslot {__version__}"},
    }
    if notification.description:
        embed["description"] = hide_home(notification.description)
    if notification.timestamp is not None:
        embed["timestamp"] = notification.timestamp.isoformat()
    payload: dict[str, object] = {
        "username": settings.username,
        "embeds": [embed],
        # Only the configured mention may ping anyone; text from recordings or
        # paths must never turn into @everyone.
        "allowed_mentions": {"parse": ["users", "roles"] if settings.mention else []},
    }
    if settings.mention:
        payload["content"] = settings.mention
    return payload


# (url, body, timeout) -> (status, headers, response body)
Poster = Callable[[str, bytes, float], tuple[int, Mapping[str, str], bytes]]


def urllib_post(url: str, body: bytes, timeout: float) -> tuple[int, Mapping[str, str], bytes]:
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            # Discord rejects requests without a descriptive User-Agent.
            "User-Agent": f"recslot/{__version__}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=tls_context()) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers or {}), exc.read()


class Notifier(Protocol):
    def send(self, notification: Notification) -> None: ...

    def close(self, timeout: float) -> None: ...


@dataclass
class DiscordNotifier:
    """Posts notifications on one background thread so that recording is never delayed.

    A single worker sends them one at a time, so they arrive in the order they were sent.
    """

    settings: DiscordSettings
    on_error: Callable[[str], None] = lambda message: None
    post: Poster = urllib_post
    sleep: Callable[[float], None] = time.sleep
    timeout: float = SEND_TIMEOUT
    _queue: "queue.Queue[Notification | None]" = field(default_factory=queue.Queue)
    _worker: threading.Thread | None = None

    def send(self, notification: Notification) -> None:
        if not notification.wanted(self.settings.events):
            return
        if self._worker is None:
            self._worker = threading.Thread(target=self._work, name="recslot-notify", daemon=True)
            self._worker.start()
        self._queue.put(notification)

    def _work(self) -> None:
        while (notification := self._queue.get()) is not None:
            try:
                self.deliver(notification)
            except NotifyError as exc:
                self.on_error(str(exc))
            except Exception as exc:  # keep the worker alive for later notifications
                self.on_error(self._clean(f"{type(exc).__name__}: {exc}"))

    def deliver(self, notification: Notification) -> None:
        """Send now, on the calling thread. Raises NotifyError (with the URL masked)."""
        body = json.dumps(build_payload(self.settings, notification)).encode("utf-8")
        network_waits = list(NETWORK_RETRY_WAITS)
        rate_limited = False
        while True:
            try:
                status, headers, response = self.post(self.settings.webhook_url, body, self.timeout)
            except OSError as exc:
                # A weak network (a hotspot just joined) often works a few seconds later.
                # An answer from Discord is not retried: it would refuse the same body again.
                if network_waits:
                    self.sleep(network_waits.pop(0))
                    continue
                raise NotifyError(self._clean(f"cannot reach Discord: {exc}")) from None
            except Exception as exc:  # its text may hold the URL: never show it as it is
                raise NotifyError(self._clean(f"{type(exc).__name__}: {exc}")) from None
            if 200 <= status < 300:
                return
            if status == 429 and not rate_limited:
                rate_limited = True
                self.sleep(min(_retry_after(headers, response), MAX_RETRY_WAIT))
                continue
            raise NotifyError(self._clean(f"Discord returned HTTP {status}: {_reason(response)}"))

    def close(self, timeout: float) -> None:
        """Wait up to ``timeout`` seconds for queued notifications, then stop the worker."""
        if self._worker is None:
            return
        self._queue.put(None)
        self._worker.join(timeout)
        self._worker = None

    def _clean(self, message: str) -> str:
        """The message without the URL, nor its id or token alone, as in the path of a request."""
        message = message.replace(self.settings.webhook_url, self.settings.masked_url)
        for part in urlsplit(self.settings.webhook_url).path.strip("/").split("/")[-2:]:
            message = message.replace(part, "****")
        return message


@dataclass
class DryRunNotifier:
    """Logs what would be sent instead of sending it."""

    settings: DiscordSettings
    log: Callable[[str], None]

    def send(self, notification: Notification) -> None:
        if notification.wanted(self.settings.events):
            self.log(f"dry-run: would send '{notification.title}' to {self.settings.masked_url}")

    def close(self, timeout: float) -> None:
        pass


def _retry_after(headers: Mapping[str, str], body: bytes) -> float:
    try:
        return float(json.loads(body).get("retry_after", 1.0))
    except (ValueError, AttributeError):
        pass
    for key, value in headers.items():
        if key.lower() == "retry-after":
            try:
                return float(value)
            except ValueError:
                break
    return 1.0


def _reason(body: bytes) -> str:
    try:
        return str(json.loads(body).get("message", "")) or "no details"
    except (ValueError, AttributeError):
        return body[:200].decode("utf-8", "replace") or "no details"


def resolve_settings(
    configured: "DiscordConfig | None", environ: Mapping[str, str]
) -> DiscordSettings | None:
    """Combine the config file with the environment; None means notifications are off."""
    url = environ.get(ENV_WEBHOOK_URL, "").strip() or (
        configured.webhook_url if configured else None
    )
    if not url:
        return None
    try:
        validate_webhook_url(url)
    except ValueError as exc:
        source = ENV_WEBHOOK_URL if environ.get(ENV_WEBHOOK_URL, "").strip() else "config"
        raise NotifyError(f"{source}: {exc}") from None
    if configured is None:
        return DiscordSettings(webhook_url=url)
    return DiscordSettings(
        webhook_url=url,
        username=configured.username,
        events=configured.events,
        mention=configured.mention,
    )


@dataclass(frozen=True)
class DiscordConfig:
    """The ``[notify.discord]`` table; webhook_url may come from the environment instead."""

    webhook_url: str | None = None
    username: str = DEFAULT_USERNAME
    events: frozenset[str] = DEFAULT_EVENTS
    mention: str = ""

    def __repr__(self) -> str:  # keep the secret out of tracebacks and debug output
        url = mask_webhook_url(self.webhook_url) if self.webhook_url else None
        return (
            f"DiscordConfig(webhook_url={url!r}, username={self.username!r}, "
            f"events={sorted(self.events)!r}, mention={self.mention!r})"
        )
