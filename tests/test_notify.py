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
        with pytest.raises(ValueError) as info:
            validate_webhook_url(url + "SECRETPART")
        assert "SECRETPART" not in str(info.value)

    def test_repr_never_shows_the_token(self) -> None:
        assert TOKEN not in repr(DiscordSettings(URL))
        assert TOKEN not in repr(DiscordConfig(webhook_url=URL))
        assert TOKEN not in DiscordSettings(URL).describe()


class TestResolveSettings:
    def test_off_when_nothing_is_set(self) -> None:
        assert resolve_settings(None, {}) is None
        assert resolve_settings(DiscordConfig(), {}) is None

    def test_environment_wins_over_config(self) -> None:
        configured = DiscordConfig(webhook_url=OTHER_URL, events=frozenset({"warn"}))
        settings = resolve_settings(configured, {ENV_WEBHOOK_URL: URL})
        assert settings is not None
        assert settings.webhook_url == URL
        assert settings.events == frozenset({"warn"})  # other options still from config

    def test_config_only(self) -> None:
        settings = resolve_settings(DiscordConfig(webhook_url=URL, mention="<@1>"), {})
        assert settings is not None and settings.mention == "<@1>"
        assert settings.username == "recslot notify bot"

    def test_invalid_environment_value(self) -> None:
        with pytest.raises(NotifyError, match=ENV_WEBHOOK_URL) as info:
            resolve_settings(None, {ENV_WEBHOOK_URL: "https://example.com/x/SECRET"})
        assert "SECRET" not in str(info.value)


class TestConfigFile:
    def test_full_table(self) -> None:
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
        with pytest.raises(ConfigError, match=message) as info:
            parse_config({"notify": table})
        assert "SECRET" not in str(info.value)


# ------------------------------------------------------------------ sending


class TestPayload:
    def test_embed(self) -> None:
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
        payload = build_payload(DiscordSettings(URL, mention="<@42>"), Notification("warn", "x"))
        assert payload["content"] == "<@42>"
        assert payload["allowed_mentions"] == {"parse": ["users", "roles"]}


class TestDiscordNotifier:
    def test_delivers_json_with_timeout(self) -> None:
        post = FakePost()
        DiscordNotifier(DiscordSettings(URL), post=post).deliver(Notification("start", "hi"))
        url, body, timeout = post.calls[0]
        assert url == URL and body["embeds"][0]["title"] == "hi" and timeout == 5.0  # type: ignore[index]

    def test_retries_once_after_rate_limit(self) -> None:
        waits: list[float] = []
        post = FakePost((429, {}, b'{"retry_after": 1.5}'), (204, {}, b""))
        DiscordNotifier(DiscordSettings(URL), post=post, sleep=waits.append).deliver(
            Notification("start", "hi")
        )
        assert len(post.calls) == 2 and waits == [1.5]

    def test_rate_limit_wait_is_capped(self) -> None:
        waits: list[float] = []
        post = FakePost((429, {"Retry-After": "120"}, b""), (204, {}, b""))
        DiscordNotifier(DiscordSettings(URL), post=post, sleep=waits.append).deliver(
            Notification("start", "hi")
        )
        assert waits == [10.0]

    def test_http_error_is_reported_without_the_url(self) -> None:
        post = FakePost((404, {}, b'{"message": "Unknown Webhook"}'))
        with pytest.raises(NotifyError, match="HTTP 404: Unknown Webhook") as info:
            DiscordNotifier(DiscordSettings(URL), post=post).deliver(Notification("start", "hi"))
        assert TOKEN not in str(info.value)

    def test_network_error_is_reported_without_the_url(self) -> None:
        def broken(url: str, body: bytes, timeout: float):  # type: ignore[no-untyped-def]
            raise OSError(f"connection refused while posting to {url}")

        with pytest.raises(NotifyError) as info:
            DiscordNotifier(DiscordSettings(URL), post=broken, sleep=lambda s: None).deliver(
                Notification("start", "hi")
            )
        assert TOKEN not in str(info.value)
        assert "****/****" in str(info.value)

    def test_network_error_is_sent_again_twice_at_most(self) -> None:
        # Reported: on a hotspot just joined, the start notice timed out once and was lost.
        waits: list[float] = []
        post = FakePost(TimeoutError("handshake timed out"), OSError("no route"), (204, {}, b""))
        DiscordNotifier(DiscordSettings(URL), post=post, sleep=waits.append).deliver(
            Notification("start", "hi")
        )
        assert len(post.calls) == 3 and waits == [2.0, 5.0]

    def test_network_error_gives_up_after_three_tries(self) -> None:
        post = FakePost(OSError("a"), OSError("b"), OSError("c"), (204, {}, b""))
        with pytest.raises(NotifyError, match="cannot reach Discord: c"):
            DiscordNotifier(DiscordSettings(URL), post=post, sleep=lambda s: None).deliver(
                Notification("start", "hi")
            )
        assert len(post.calls) == 3

    def test_refusal_from_discord_is_not_sent_again(self) -> None:
        post = FakePost((400, {}, b'{"message": "Invalid Form Body"}'), (204, {}, b""))
        with pytest.raises(NotifyError, match="HTTP 400"):
            DiscordNotifier(DiscordSettings(URL), post=post, sleep=lambda s: None).deliver(
                Notification("start", "hi")
            )
        assert len(post.calls) == 1

    def test_send_runs_in_background_and_filters_events(self) -> None:
        post = FakePost()
        errors: list[str] = []
        notifier = DiscordNotifier(
            DiscordSettings(URL, events=frozenset({"start"})), post=post, on_error=errors.append
        )
        notifier.send(Notification("start", "a"))
        notifier.send(Notification("complete", "b"))  # not selected
        notifier.close(5)
        assert [call[1]["embeds"][0]["title"] for call in post.calls] == ["a"]  # type: ignore[index]
        assert errors == []

    def test_background_sends_keep_their_order(self) -> None:
        # Reported: "complete" arrived before the "warn" that was sent first.
        import threading

        first_started = threading.Event()
        release = threading.Event()
        titles: list[str] = []

        def slow_first(url: str, body: bytes, timeout: float):  # type: ignore[no-untyped-def]
            title = json.loads(body)["embeds"][0]["title"]
            if title == "warn":
                first_started.set()
                release.wait(5)
            titles.append(title)
            return 204, {}, b""

        notifier = DiscordNotifier(
            DiscordSettings(URL, events=frozenset({"warn", "complete"})), post=slow_first
        )
        notifier.send(Notification("warn", "warn"))
        assert first_started.wait(5)
        notifier.send(Notification("complete", "complete"))
        release.set()
        notifier.close(5)
        assert titles == ["warn", "complete"]

    def test_close_without_sends_is_harmless(self) -> None:
        DiscordNotifier(DiscordSettings(URL), post=FakePost()).close(1)

    def test_background_failure_goes_to_on_error(self) -> None:
        errors: list[str] = []
        notifier = DiscordNotifier(
            DiscordSettings(URL), post=FakePost((500, {}, b"")), on_error=errors.append
        )
        notifier.send(Notification("start", "a"))
        notifier.close(5)
        assert errors and "HTTP 500" in errors[0] and TOKEN not in errors[0]

    def test_dry_run_notifier_only_logs(self) -> None:
        lines: list[str] = []
        DryRunNotifier(DiscordSettings(URL), lines.append).send(Notification("start", "a"))
        assert lines == ["dry-run: would send 'a' to https://discord.com/api/webhooks/****/****"]


# ------------------------------------------------------------------- runner


def schedule() -> Schedule:
    return Schedule(start_at=T0 + timedelta(minutes=1), duration=timedelta(minutes=30))


class TestRunnerNotifications:
    def test_start_and_complete(self, harness: Harness) -> None:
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
        notifier = RecordingNotifier()
        harness.clock.at(T0 + timedelta(minutes=5), harness.store.request_stop)
        assert harness.runner(schedule(), notifier=notifier).run() is Outcome.STOPPED
        assert notifier.sent[-1].title == "録画を停止しました"
        assert dict(notifier.sent[-1].fields)["結果"] == "途中で停止（recslot stop）"

    def test_cancel_before_start_sends_nothing(self, harness: Harness) -> None:
        notifier = RecordingNotifier()
        harness.clock.at(T0 + timedelta(seconds=10), harness.store.request_stop)
        harness.runner(schedule(), notifier=notifier).run()
        assert notifier.sent == []

    def test_already_recording_cancel_is_a_warning(self, harness: Harness) -> None:
        notifier = RecordingNotifier()
        harness.detector.results = [Detection.RECORDING_LIKELY]
        harness.prompter._interactive = False
        harness.runner(schedule(), watch_dir=Path("C:/v"), notifier=notifier).run()
        assert [n.kind for n in notifier.sent] == ["warn"]

    def test_out_of_sync_warning(self, harness: Harness) -> None:
        notifier = RecordingNotifier()
        harness.detector.results = [
            Detection.NOT_DETECTED,
            Detection.NOT_DETECTED,
            Detection.RECORDING_LIKELY,
        ]
        harness.runner(schedule(), watch_dir=Path("C:/v"), notifier=notifier).run()
        assert [n.kind for n in notifier.sent] == ["start", "warn", "complete"]

    def test_error_is_notified_and_stop_still_sent(self, harness: Harness) -> None:
        notifier = RecordingNotifier()
        harness.clock.at(T0 + timedelta(minutes=5), _boom)
        with pytest.raises(RuntimeError):
            harness.runner(schedule(), notifier=notifier).run()
        assert [n.kind for n in notifier.sent] == ["start", "error"]
        assert harness.sent_keys() == ["alt+f9", "alt+f9"]

    def test_broken_notifier_does_not_break_the_run(self, harness: Harness) -> None:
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
        post = FakePost()
        code = cmd_notify(
            parse("notify", "test"), Config(), environ={ENV_WEBHOOK_URL: URL}, post=post
        )
        assert code == 0 and len(post.calls) == 1
        out = capsys.readouterr().out
        assert "Sent a test notification to https://discord.com/api/webhooks/****/****" in out
        assert TOKEN not in out

    def test_notify_test_without_url(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert cmd_notify(parse("notify", "test"), Config(), environ={}) == 1
        assert "RECSLOT_DISCORD_WEBHOOK_URL" in capsys.readouterr().err

    @pytest.mark.lang("en")
    def test_status_shows_masked_target(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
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
    # Reported: a 30 s recording was shown as 0:00:31 because the time was rounded up.
    assert format_length(timedelta(seconds=seconds)) == text


class TestAlsoFor:
    def test_sent_for_a_related_event_even_without_error(self) -> None:
        post = FakePost()
        notifier = DiscordNotifier(DiscordSettings(URL), post=post)  # start and complete only
        notifier.send(Notification("error", "plain error"))
        notifier.send(Notification("error", "could not stop", also_for=frozenset({"complete"})))
        notifier.close(5)
        titles = [call[1]["embeds"][0]["title"] for call in post.calls]  # type: ignore[index]
        assert titles == ["could not stop"]

    def test_not_sent_when_neither_event_is_chosen(self) -> None:
        settings = DiscordSettings(URL, events=frozenset({"warn"}))
        assert not Notification("error", "x", also_for=frozenset({"start"})).wanted(settings.events)
        assert Notification("error", "x").wanted(frozenset({"error"}))
