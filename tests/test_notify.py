"""Discord notifications through a webhook: keeping the URL secret, reading the settings, the
message sent, retries, and the notices a run sends. The webhooks here are made up, and posting is
faked.
"""

import io
import json
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

import pytest

from recslot.cli import build_parser, cmd_notify, cmd_run, cmd_status, describe_notifications
from recslot.config import Config, ConfigError, parse_config
from recslot.detect import Detection
from recslot.notify import (
    ENV_WEBHOOK_URL,
    DiscordConfig,
    DiscordNotifier,
    DiscordSettings,
    DryRunNotifier,
    Notification,
    NotifyError,
    build_payload,
    mask_webhook_url,
    resolve_settings,
    validate_webhook_url,
)
from recslot.runner import Outcome, format_length
from recslot.schedule import Schedule
from recslot.state import StateStore
from tests.conftest import T0, FakeClock, Harness

# A made-up webhook: the id and token are not real.
URL = "https://discord.com/api/webhooks/123456789012345678/AbCdEfGhIjKlMnOpQrStUvWxYz0123456789-_"
OTHER_URL = "https://discord.com/api/webhooks/987654321098765432/ZyXwVuTsRqPoNmLkJiHgFeDcBa"
TOKEN = URL.rsplit("/", 1)[1]


class FakePost:
    """Answers in turn, keeping the last answer; an exception in the list is raised."""

    def __init__(self, *responses: tuple[int, dict[str, str], bytes] | OSError) -> None:
        self.responses = list(responses) or [(204, {}, b"")]
        self.calls: list[tuple[str, dict[str, object], float]] = []

    def __call__(
        self, url: str, body: bytes, timeout: float
    ) -> tuple[int, Mapping[str, str], bytes]:
        self.calls.append((url, json.loads(body), timeout))
        answer = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(answer, OSError):
            raise answer
        return answer


class RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[Notification] = []
        self.closed = False

    def send(self, notification: Notification) -> None:
        self.sent.append(notification)

    def close(self, timeout: float) -> None:
        self.closed = True


# ---------------------------------------------------------------- the secret


class TestUrl:
    def test_mask_hides_token_and_id(self) -> None:
        """Checks: mask_webhook_url on a webhook URL.
        Expected: both the ID and the token are replaced by ****; no part of the ID is left.
        """
        masked = mask_webhook_url(URL)
        assert masked == "https://discord.com/api/webhooks/****/****"
        assert TOKEN not in masked and "1234" not in masked  # no part of the id either

    @pytest.mark.parametrize(
        "url",
        [
            URL,
            "https://discordapp.com/api/webhooks/1/abc",
            "https://ptb.discord.com/api/webhooks/1/abc",
        ],
    )
    def test_valid(self, url: str) -> None:
        """Checks: webhook URLs on discord.com, discordapp.com and ptb.discord.com.
        Expected: accepted.
        """
        validate_webhook_url(url)

    @pytest.mark.parametrize(
        "url",
        [
            "http://discord.com/api/webhooks/1/abc",  # not https
            "https://example.com/api/webhooks/1/abc",  # another host
            "https://discord.com.evil.example/api/webhooks/1/abc",
            "https://discord.com/api/webhooks/1",  # no token
            "https://discord.com/channels/1/2",
            "not a url",
        ],
    )
    def test_invalid_and_error_does_not_leak_it(self, url: str) -> None:
        """Checks: http, another host, a host that only starts with discord.com, no token, a channel
            link and text that is not a URL.
        Expected: ValueError, and its message does not hold the URL.
        """
        with pytest.raises(ValueError) as info:
            validate_webhook_url(url + "SECRETPART")
        assert "SECRETPART" not in str(info.value)

    def test_repr_never_shows_the_token(self) -> None:
        """Checks: repr() of the settings and the config, and describe().
        Expected: the token appears in none of them.
        """
        assert TOKEN not in repr(DiscordSettings(URL))
        assert TOKEN not in repr(DiscordConfig(webhook_url=URL))
        assert TOKEN not in DiscordSettings(URL).describe()


class TestResolveSettings:
    def test_off_when_nothing_is_set(self) -> None:
        """Checks: no config and an empty config, with no environment variable.
        Expected: notifications are off.
        """
        assert resolve_settings(None, {}) is None
        assert resolve_settings(DiscordConfig(), {}) is None

    def test_environment_wins_over_config(self) -> None:
        """Checks: a URL in the environment and another in config.toml.
        Expected: the environment's URL, with the other options from the file.
        """
        configured = DiscordConfig(webhook_url=OTHER_URL, events=frozenset({"warn"}))
        settings = resolve_settings(configured, {ENV_WEBHOOK_URL: URL})
        assert settings is not None
        assert settings.webhook_url == URL
        assert settings.events == frozenset({"warn"})  # other options still from config

    def test_config_only(self) -> None:
        """Checks: a URL and a mention in config.toml only.
        Expected: those values, and the default username.
        """
        settings = resolve_settings(DiscordConfig(webhook_url=URL, mention="<@1>"), {})
        assert settings is not None and settings.mention == "<@1>"
        assert settings.username == "recslot notify bot"

    def test_invalid_environment_value(self) -> None:
        """Checks: an environment variable that is not a webhook URL.
        Expected: NotifyError naming the variable, without its value.
        """
        with pytest.raises(NotifyError, match=ENV_WEBHOOK_URL) as info:
            resolve_settings(None, {ENV_WEBHOOK_URL: "https://example.com/x/SECRET"})
        assert "SECRET" not in str(info.value)


class TestConfigFile:
    def test_full_table(self) -> None:
        """Checks: [notify.discord] with every key.
        Expected: each value is read.
        """
        config = parse_config(
            {
                "notify": {
                    "discord": {
                        "webhook_url": URL,
                        "username": "my bot",
                        "events": ["start", "complete", "warn"],
                        "mention": "<@42>",
                    }
                }
            }
        )
        assert config.discord == DiscordConfig(
            URL, "my bot", frozenset({"start", "complete", "warn"}), "<@42>"
        )

    def test_table_without_url_is_allowed(self) -> None:
        """Checks: [notify.discord] with events but no URL.
        Expected: accepted.
        Notes: the URL may come from the environment while the options stay in the file.
        """
        # The URL may come from the environment while the options stay in the file.
        config = parse_config({"notify": {"discord": {"events": ["error"]}}})
        assert config.discord == DiscordConfig(events=frozenset({"error"}))

    @pytest.mark.lang("en")  # the message is checked in English
    @pytest.mark.parametrize(
        ("table", "message"),
        [
            ({"discord": {"webhook_url": "https://example.com/hook/SECRET"}}, "webhook_url"),
            ({"discord": {"events": ["start", "explode"]}}, "unknown event"),
            ({"discord": {"events": "start"}}, "list of strings"),
            ({"discord": {"colour": "red"}}, "unknown key"),
            ({"slack": {}}, "unknown key"),
            ({"discord": {"username": 3}}, "must be a string"),
        ],
    )
    def test_errors(self, table: dict[str, object], message: str) -> None:
        """Checks: a bad URL, an unknown event, events as a string, an unknown key, another service,
            and a username that is not text.
        Expected: ConfigError with the reason, and never the URL's secret part.
        Notes: checked in English.
        """
        with pytest.raises(ConfigError, match=message) as info:
            parse_config({"notify": table})
        assert "SECRET" not in str(info.value)


# ------------------------------------------------------------------ sending


class TestPayload:
    def test_embed(self) -> None:
        """Checks: the payload of a start notice.
        Expected: the username, one embed with the title, the start color, the fields and the time,
            no mentions and no content.
        """
        note = Notification("start", "録画を開始しました", (("開始", "21:00:00"),), timestamp=T0)
        payload = build_payload(DiscordSettings(URL), note)
        assert payload["username"] == "recslot notify bot"
        embed = payload["embeds"][0]  # type: ignore[index]
        assert embed["title"] == "録画を開始しました"
        assert embed["color"] == 0x43A047
        assert embed["fields"] == [{"name": "開始", "value": "21:00:00", "inline": True}]
        assert embed["timestamp"] == T0.isoformat()
        assert payload["allowed_mentions"] == {"parse": []}
        assert "content" not in payload

    def test_mention(self) -> None:
        """Checks: the payload of a notice with a mention set.
        Expected: the mention as content, with users and roles allowed to be mentioned.
        """
        payload = build_payload(DiscordSettings(URL, mention="<@42>"), Notification("warn", "x"))
        assert payload["content"] == "<@42>"
        assert payload["allowed_mentions"] == {"parse": ["users", "roles"]}


class TestDiscordNotifier:
    def test_delivers_json_with_timeout(self) -> None:
        """Checks: deliver() of one notice.
        Expected: one post to the URL with the embed and a 5 second timeout.
        """
        post = FakePost()
        DiscordNotifier(DiscordSettings(URL), post=post).deliver(Notification("start", "hi"))
        url, body, timeout = post.calls[0]
        assert url == URL and body["embeds"][0]["title"] == "hi" and timeout == 5.0  # type: ignore[index]

    def test_retries_once_after_rate_limit(self) -> None:
        """Checks: a 429 answer with retry_after 1.5, then success.
        Expected: a wait of 1.5 seconds and a second post.
        """
        waits: list[float] = []
        post = FakePost((429, {}, b'{"retry_after": 1.5}'), (204, {}, b""))
        DiscordNotifier(DiscordSettings(URL), post=post, sleep=waits.append).deliver(
            Notification("start", "hi")
        )
        assert len(post.calls) == 2 and waits == [1.5]

    def test_rate_limit_wait_is_capped(self) -> None:
        """Checks: a 429 answer asking for 120 seconds.
        Expected: the wait is cut to 10 seconds.
        """
        waits: list[float] = []
        post = FakePost((429, {"Retry-After": "120"}, b""), (204, {}, b""))
        DiscordNotifier(DiscordSettings(URL), post=post, sleep=waits.append).deliver(
            Notification("start", "hi")
        )
        assert waits == [10.0]

    def test_http_error_is_reported_without_the_url(self) -> None:
        """Checks: a 404 answer.
        Expected: NotifyError with the status and Discord's message, without the token.
        """
        post = FakePost((404, {}, b'{"message": "Unknown Webhook"}'))
        with pytest.raises(NotifyError, match="HTTP 404: Unknown Webhook") as info:
            DiscordNotifier(DiscordSettings(URL), post=post).deliver(Notification("start", "hi"))
        assert TOKEN not in str(info.value)

    def test_network_error_is_reported_without_the_url(self) -> None:
        """Checks: a network error whose text holds the URL.
        Expected: NotifyError with the URL masked.
        """

        def broken(url: str, body: bytes, timeout: float):  # type: ignore[no-untyped-def]
            raise OSError(f"connection refused while posting to {url}")

        with pytest.raises(NotifyError) as info:
            DiscordNotifier(DiscordSettings(URL), post=broken, sleep=lambda s: None).deliver(
                Notification("start", "hi")
            )
        assert TOKEN not in str(info.value)
        assert "****/****" in str(info.value)

    @pytest.mark.parametrize("query", ["", "?thread_id=1"])
    @pytest.mark.parametrize("kind", [OSError, ValueError, RuntimeError, KeyError])
    def test_no_error_shows_the_url_or_a_part_of_it(
        self, kind: type[Exception], query: str
    ) -> None:
        """Checks: errors of several kinds whose text holds the path of the URL, or all of it, sent
            now and on the thread of a recording.
        Expected: neither the id nor the token is in the error or in the log.
        Notes: an error that was no network error was logged as it was.
        """
        url = URL + query

        def broken(target: str, body: bytes, timeout: float):  # type: ignore[no-untyped-def]
            raise kind(f"{target} {target.removeprefix('https://discord.com')}")

        logged: list[str] = []
        notifier = DiscordNotifier(
            DiscordSettings(url), on_error=logged.append, post=broken, sleep=lambda s: None
        )
        with pytest.raises(NotifyError) as info:
            notifier.deliver(Notification("start", "hi"))
        notifier.send(Notification("start", "hi"))
        notifier.close(60)
        assert len(logged) == 1
        for text in (str(info.value), logged[0]):
            assert TOKEN not in text and "123456789012345678" not in text

    def test_network_error_is_sent_again_twice_at_most(self) -> None:
        """Checks: a timeout, then a network error, then success.
        Expected: three posts, after waits of 2 and 5 seconds.
        Notes: reported: on a hotspot just joined, the start notice timed out once and was lost
            (issue 27).
        """
        # Reported: on a hotspot just joined, the start notice timed out once and was lost.
        waits: list[float] = []
        post = FakePost(TimeoutError("handshake timed out"), OSError("no route"), (204, {}, b""))
        DiscordNotifier(DiscordSettings(URL), post=post, sleep=waits.append).deliver(
            Notification("start", "hi")
        )
        assert len(post.calls) == 3 and waits == [2.0, 5.0]

    def test_network_error_gives_up_after_three_tries(self) -> None:
        """Checks: three network errors in a row.
        Expected: NotifyError "cannot reach Discord" with the last error, after three posts.
        """
        post = FakePost(OSError("a"), OSError("b"), OSError("c"), (204, {}, b""))
        with pytest.raises(NotifyError, match="cannot reach Discord: c"):
            DiscordNotifier(DiscordSettings(URL), post=post, sleep=lambda s: None).deliver(
                Notification("start", "hi")
            )
        assert len(post.calls) == 3

    def test_refusal_from_discord_is_not_sent_again(self) -> None:
        """Checks: a 400 answer.
        Expected: NotifyError after one post: Discord's refusal is not retried.
        """
        post = FakePost((400, {}, b'{"message": "Invalid Form Body"}'), (204, {}, b""))
        with pytest.raises(NotifyError, match="HTTP 400"):
            DiscordNotifier(DiscordSettings(URL), post=post, sleep=lambda s: None).deliver(
                Notification("start", "hi")
            )
        assert len(post.calls) == 1

    def test_send_runs_in_background_and_filters_events(self) -> None:
        """Checks: send() of a chosen event and of one not chosen, then close().
        Expected: only the chosen one is posted, with no error.
        """
        post = FakePost()
        errors: list[str] = []
        notifier = DiscordNotifier(
            DiscordSettings(URL, events=frozenset({"start"})), post=post, on_error=errors.append
        )
        notifier.send(Notification("start", "a"))
        notifier.send(Notification("complete", "b"))  # not selected
        notifier.close(60)
        assert [call[1]["embeds"][0]["title"] for call in post.calls] == ["a"]  # type: ignore[index]
        assert errors == []

    def test_background_sends_keep_their_order(self) -> None:
        """Checks: a second notice sent while the first is still being posted.
        Expected: they arrive in the order they were sent.
        Notes: reported: "complete" arrived before the "warn" sent first.
        """
        # Reported: "complete" arrived before the "warn" that was sent first.
        import threading

        first_started = threading.Event()
        release = threading.Event()
        titles: list[str] = []

        def slow_first(url: str, body: bytes, timeout: float):  # type: ignore[no-untyped-def]
            title = json.loads(body)["embeds"][0]["title"]
            if title == "warn":
                first_started.set()
                release.wait(60)
            titles.append(title)
            return 204, {}, b""

        notifier = DiscordNotifier(
            DiscordSettings(URL, events=frozenset({"warn", "complete"})), post=slow_first
        )
        notifier.send(Notification("warn", "warn"))
        assert first_started.wait(60)
        notifier.send(Notification("complete", "complete"))
        release.set()
        notifier.close(60)
        assert titles == ["warn", "complete"]

    def test_close_without_sends_is_harmless(self) -> None:
        """Checks: close() with nothing sent.
        Expected: no error.
        """
        DiscordNotifier(DiscordSettings(URL), post=FakePost()).close(1)

    def test_background_failure_goes_to_on_error(self) -> None:
        """Checks: a background send that gets a 500 answer.
        Expected: on_error is told the status, without the token.
        """
        errors: list[str] = []
        notifier = DiscordNotifier(
            DiscordSettings(URL), post=FakePost((500, {}, b"")), on_error=errors.append
        )
        notifier.send(Notification("start", "a"))
        notifier.close(60)
        assert errors and "HTTP 500" in errors[0] and TOKEN not in errors[0]

    def test_dry_run_notifier_only_logs(self) -> None:
        """Checks: the dry-run notifier.
        Expected: one log line with the title and the masked URL; nothing is posted.
        """
        lines: list[str] = []
        DryRunNotifier(DiscordSettings(URL), lines.append).send(Notification("start", "a"))
        assert lines == ["dry-run: would send 'a' to https://discord.com/api/webhooks/****/****"]


# ------------------------------------------------------------------- runner


def schedule() -> Schedule:
    return Schedule(start_at=T0 + timedelta(minutes=1), duration=timedelta(minutes=30))


class TestRunnerNotifications:
    def test_start_and_complete(self, harness: Harness) -> None:
        """Checks: a 30 minute run that completes.
        Expected: a start notice with the start and planned stop, and a complete notice with the
            length and the result; the notifier is closed.
        """
        notifier = RecordingNotifier()
        assert harness.runner(schedule(), notifier=notifier).run() is Outcome.COMPLETED
        kinds = [(n.kind, n.title) for n in notifier.sent]
        assert kinds == [("start", "録画を開始しました"), ("complete", "録画が完了しました")]
        start = dict(notifier.sent[0].fields)
        assert start["開始"] == "2026-12-11 21:00:00"
        assert start["停止予定"] == "2026-12-11 21:30:00"
        complete = dict(notifier.sent[1].fields)
        assert complete["録画時間"] == "0:30:00"
        assert complete["結果"] == "予定どおり終了"
        assert notifier.closed

    def test_stop_request_reports_stopped(self, harness: Harness) -> None:
        """Checks: a run stopped by recslot stop.
        Expected: the last notice says the recording was stopped, by recslot stop.
        """
        notifier = RecordingNotifier()
        harness.clock.at(T0 + timedelta(minutes=5), harness.store.request_stop)
        assert harness.runner(schedule(), notifier=notifier).run() is Outcome.STOPPED
        assert notifier.sent[-1].title == "録画を停止しました"
        assert dict(notifier.sent[-1].fields)["結果"] == "途中で停止（recslot stop）"

    def test_cancel_before_start_sends_nothing(self, harness: Harness) -> None:
        """Checks: a reservation cancelled before its start.
        Expected: no notice.
        """
        notifier = RecordingNotifier()
        harness.clock.at(T0 + timedelta(seconds=10), harness.store.request_stop)
        harness.runner(schedule(), notifier=notifier).run()
        assert notifier.sent == []

    def test_already_recording_cancel_is_a_warning(self, harness: Harness) -> None:
        """Checks: a reservation cancelled because a recording was already running, with no one to
            ask.
        Expected: one warning.
        """
        notifier = RecordingNotifier()
        harness.detector.results = [Detection.RECORDING_LIKELY]
        harness.prompter._interactive = False
        harness.runner(schedule(), watch_dir=Path("C:/v"), notifier=notifier).run()
        assert [n.kind for n in notifier.sent] == ["warn"]

    def test_out_of_sync_warning(self, harness: Harness) -> None:
        """Checks: a recording that looks out of step during the run.
        Expected: start, a warning, and complete.
        """
        notifier = RecordingNotifier()
        harness.detector.results = [
            Detection.NOT_DETECTED,
            Detection.NOT_DETECTED,
            Detection.RECORDING_LIKELY,
        ]
        harness.runner(schedule(), watch_dir=Path("C:/v"), notifier=notifier).run()
        assert [n.kind for n in notifier.sent] == ["start", "warn", "complete"]

    def test_error_is_notified_and_stop_still_sent(self, harness: Harness) -> None:
        """Checks: an error 5 minutes into the run.
        Expected: start and error notices, and the stop key is still sent.
        """
        notifier = RecordingNotifier()
        harness.clock.at(T0 + timedelta(minutes=5), _boom)
        with pytest.raises(RuntimeError):
            harness.runner(schedule(), notifier=notifier).run()
        assert [n.kind for n in notifier.sent] == ["start", "error"]
        assert harness.sent_keys() == ["alt+f9", "alt+f9"]

    def test_broken_notifier_does_not_break_the_run(self, harness: Harness) -> None:
        """Checks: a notifier that raises on every send.
        Expected: the run completes, and the log says the notice was not sent.
        """

        class Broken(RecordingNotifier):
            def send(self, notification: Notification) -> None:
                raise RuntimeError("nope")

        assert harness.runner(schedule(), notifier=Broken()).run() is Outcome.COMPLETED
        assert "notification not sent" in harness.log


def _boom() -> None:
    raise RuntimeError("boom")


# ---------------------------------------------------------------------- CLI


def parse(*argv: str):  # type: ignore[no-untyped-def]
    return build_parser().parse_args(list(argv))


class TestCli:
    def test_dry_run_logs_instead_of_sending(self, tmp_path: Path) -> None:
        """Checks: run --dry-run with a webhook set.
        Expected: the log shows the masked target and what would be sent, never the token.
        """
        out = io.StringIO()
        args = parse("run", "--now", "--duration", "10s", "--dry-run")
        cmd_run(
            args,
            Config(discord=DiscordConfig(webhook_url=URL)),
            clock=FakeClock(),
            store=StateStore(tmp_path),
            stdout=out,
        )
        log = out.getvalue()
        assert "NOTIFY Discord https://discord.com/api/webhooks/****/****" in log
        assert "NOTIFY dry-run: would send '録画を開始しました'" in log
        assert TOKEN not in log

    def test_no_notify(self, tmp_path: Path) -> None:
        """Checks: run with --no-notify.
        Expected: no notification lines.
        """
        out = io.StringIO()
        args = parse("run", "--now", "--duration", "10s", "--dry-run", "--no-notify")
        cmd_run(
            args,
            Config(discord=DiscordConfig(webhook_url=URL)),
            clock=FakeClock(),
            store=StateStore(tmp_path),
            stdout=out,
        )
        assert "NOTIFY" not in out.getvalue()

    @pytest.mark.lang("en")
    def test_notify_test_sends_one_message(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: notify test with the URL in the environment.
        Expected: exit code 0, one post, and the masked target in the output.
        Notes: checked in English.
        """
        post = FakePost()
        code = cmd_notify(
            parse("notify", "test"), Config(), environ={ENV_WEBHOOK_URL: URL}, post=post
        )
        assert code == 0 and len(post.calls) == 1
        out = capsys.readouterr().out
        assert "Sent a test notification to https://discord.com/api/webhooks/****/****" in out
        assert TOKEN not in out

    def test_notify_test_without_url(self, capsys: pytest.CaptureFixture[str]) -> None:
        """Checks: notify test with no URL.
        Expected: exit code 1, and the error names the environment variable.
        """
        assert cmd_notify(parse("notify", "test"), Config(), environ={}) == 1
        assert "RECSLOT_DISCORD_WEBHOOK_URL" in capsys.readouterr().err

    @pytest.mark.lang("en")
    def test_status_shows_masked_target(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Checks: status with a webhook set.
        Expected: the masked target and the events, never the token.
        Notes: checked in English.
        """
        cmd_status(
            parse("status"), Config(), store=StateStore(tmp_path), environ={ENV_WEBHOOK_URL: URL}
        )
        out = capsys.readouterr().out
        assert (
            "Notifications: Discord https://discord.com/api/webhooks/****/****"
            " (events: start, complete)" in out
        )
        assert TOKEN not in out

    @pytest.mark.lang("en")
    def test_status_when_off(self) -> None:
        """Checks: the notifications line with nothing set.
        Expected: it starts with "off".
        Notes: checked in English.
        """
        assert describe_notifications(Config(), {}).startswith("off")


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (30.12, "0:00:30"),
        (30.6, "0:00:31"),
        (29.9, "0:00:30"),
        (5400.2, "1:30:00"),
        (-1, "0:00:00"),
    ],
)
def test_recorded_length_is_rounded_to_nearest_second(seconds: float, text: str) -> None:
    """Checks: recorded lengths of 30.12, 30.6, 29.9, 5400.2 and -1 seconds.
    Expected: rounded to the nearest second; a negative length is 0:00:00.
    Notes: reported: a 30 second recording was shown as 0:00:31.
    """
    # Reported: a 30 s recording was shown as 0:00:31 because the time was rounded up.
    assert format_length(timedelta(seconds=seconds)) == text


class TestAlsoFor:
    def test_sent_for_a_related_event_even_without_error(self) -> None:
        """Checks: two error notices with the default events (start and complete), one also for
            complete.
        Expected: only the one also for complete is sent.
        """
        post = FakePost()
        notifier = DiscordNotifier(DiscordSettings(URL), post=post)  # start and complete only
        notifier.send(Notification("error", "plain error"))
        notifier.send(Notification("error", "could not stop", also_for=frozenset({"complete"})))
        notifier.close(60)
        titles = [call[1]["embeds"][0]["title"] for call in post.calls]  # type: ignore[index]
        assert titles == ["could not stop"]

    def test_not_sent_when_neither_event_is_chosen(self) -> None:
        """Checks: wanted() when neither the event nor its related event is chosen, and when the
            event is.
        Expected: False, then True.
        """
        settings = DiscordSettings(URL, events=frozenset({"warn"}))
        assert not Notification("error", "x", also_for=frozenset({"start"})).wanted(settings.events)
        assert Notification("error", "x").wanted(frozenset({"error"}))
