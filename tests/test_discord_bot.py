"""The Discord bot behind /status, against a made-up Discord: a fake gateway plays a list of
messages per connection, and HTTP requests are recorded. The token and IDs are made up.
"""

import json
import threading
from collections.abc import Callable, Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from recslot import discord_bot
from recslot.config import ConfigError, parse_config
from recslot.discord_bot import (
    ENV_BOT_TOKEN,
    MAX_WAIT,
    OFFLINE_MAX_WAIT,
    BotConfig,
    BotError,
    BotSettings,
    BotState,
    DiscordBot,
    resolve_bot_settings,
)
from recslot.report import Report

TOKEN = "AAAA.bbbb.cccc-dddd_secret"
OWNER = "123456789012345678"
HELLO = {"op": 10, "d": {"heartbeat_interval": 40000}}
READY = {"op": 0, "s": 1, "t": "READY", "d": {"application": {"id": "42"}}}


def interaction(user: str = OWNER, name: str = "status", direct: bool = False) -> dict[str, Any]:
    who = {"user": {"id": user}}
    return {
        "op": 0,
        "s": 2,
        "t": "INTERACTION_CREATE",
        "d": {
            "id": "7",
            "token": "answer-token",
            "application_id": "42",
            "type": 2,
            "data": {"name": name},
            **(who if direct else {"member": who}),
        },
    }


class Closed(Exception):
    def __init__(self, code: int | None = None) -> None:
        super().__init__(f"closed {code}")
        self.rcvd = SimpleNamespace(code=code) if code else None


class Gateway:
    """Connections that each play a list of messages; an exception in it is raised."""

    def __init__(self, *scripts: list[Any]) -> None:
        self.scripts = list(scripts)
        self.sent: list[dict[str, Any]] = []
        self.connections = 0
        self.now = 0.0

    def __call__(self) -> "Gateway":
        self.connections += 1
        self.script = self.scripts.pop(0)
        return self

    def __enter__(self) -> "Gateway":
        return self

    def __exit__(self, *exc: object) -> None:
        pass

    def recv(self, timeout: float | None = None) -> str:
        item = self.script.pop(0)
        if item == "silence":
            self.now += timeout or 0.0
            raise TimeoutError
        if callable(item):
            item()
            raise TimeoutError
        if isinstance(item, Exception):
            raise item
        return json.dumps(item)

    def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    def close(self) -> None:
        pass


class Bot:
    """A DiscordBot that runs on the test's thread and records what it does."""

    def __init__(
        self,
        *scripts: list[Any],
        report: Callable[[], Report] = lambda: Report(
            "start", "録画中", (("残り時間", "1:00:00"),)
        ),
        status: int = 204,
    ) -> None:
        self.gateway = Gateway(*scripts)
        self.requests: list[tuple[str, str, dict[str, Any], Mapping[str, str]]] = []
        self.events: list[tuple[str, str]] = []
        self.waits: list[float] = []
        self.status = status
        self.bot = DiscordBot(
            BotSettings(TOKEN, OWNER),
            report,
            lambda message, level: self.events.append((message, level)),
            connect=self.gateway,  # type: ignore[arg-type]
            request=self.request,
            monotonic=lambda: self.gateway.now,
            wait=self.wait,
        )

    def request(
        self, method: str, url: str, body: bytes, headers: Mapping[str, str], timeout: float
    ) -> tuple[int, bytes]:
        self.requests.append((method, url, json.loads(body), headers))
        return self.status, b'{"message": "no"}'

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        if not self.gateway.scripts:
            self.bot.close()

    def run(self) -> "Bot":
        self.bot.run()
        for thread in threading.enumerate():
            if thread.name == "recslot-bot-answer":
                thread.join(60)
        return self

    def warnings(self) -> list[str]:
        return [message for message, level in self.events if level == "warn"]


END = Closed()


class TestAnswer:
    @pytest.mark.parametrize("direct", [False, True])
    def test_the_owner_gets_the_report(self, direct: bool) -> None:
        """Checks: /status from the owner, in a server and in a direct message.
        Expected: a deferred answer seen by the owner only, then the report as an embed with no
            mentions; neither request carries the bot token.
        """
        bot = Bot([HELLO, interaction(direct=direct), END]).run()
        (promise, answer) = bot.requests
        assert promise[:3] == (
            "POST",
            "https://discord.com/api/v10/interactions/7/answer-token/callback",
            {"type": 5, "data": {"flags": 64}},  # seen by the owner only
        )
        assert answer[:2] == (
            "PATCH",
            "https://discord.com/api/v10/webhooks/42/answer-token/messages/@original",
        )
        (embed,) = answer[2]["embeds"]
        assert embed["title"] == "録画中"
        assert embed["fields"] == [{"name": "残り時間", "value": "1:00:00", "inline": True}]
        assert answer[2]["allowed_mentions"] == {"parse": []}
        assert all("Authorization" not in request[3] for request in bot.requests)

    def test_the_promise_comes_before_the_check(self) -> None:
        """Checks: the order of the deferred answer and the report.
        Expected: the report is built after the first request.
        Notes: Discord drops an interaction that is not answered within 3 seconds.
        """
        order: list[str] = []
        bot = Bot([HELLO, interaction(), END])

        def report() -> Report:
            order.append(f"report after {len(bot.requests)} request")
            return Report("start", "x")

        bot.bot._report = report
        bot.run()
        assert order == ["report after 1 request"]

    def test_nobody_else_learns_anything(self) -> None:
        """Checks: /status from another user.
        Expected: one private answer saying the bot answers only its user; the report is never
            built.
        """

        def report() -> Report:
            raise AssertionError("must not look")

        bot = Bot([HELLO, interaction(user="999999999999999999"), END], report=report).run()
        ((_, url, data, _),) = bot.requests
        assert url.endswith("/callback")
        assert data["type"] == 4 and data["data"]["flags"] == 64
        assert data["data"]["content"] == "この bot は、設定したユーザーにだけ答えます。"

    def test_a_message_without_a_user_is_refused(self) -> None:
        """Checks: an interaction with no user.
        Expected: refused, like another user.
        """
        message = interaction()
        del message["d"]["member"]
        bot = Bot([HELLO, message, END]).run()
        assert [request[2]["type"] for request in bot.requests] == [4]

    def test_other_commands_are_ignored(self) -> None:
        """Checks: a command other than /status.
        Expected: no request.
        """
        assert Bot([HELLO, interaction(name="stop"), END]).run().requests == []

    def test_a_failed_check_is_answered_too(self) -> None:
        """Checks: /status when building the report raises OSError.
        Expected: the owner is told the state could not be checked, and the error is logged as a
            warning.
        """

        def report() -> Report:
            raise OSError("disk gone")

        bot = Bot([HELLO, interaction(), END], report=report).run()
        assert bot.requests[-1][2]["content"] == "状態を確認できませんでした。"
        assert "disk gone" in bot.warnings()[0]

    def test_ids_cannot_lead_to_another_address(self) -> None:
        """Checks: an interaction ID that holds "../".
        Expected: no request, and one warning.
        """
        message = interaction()
        message["d"]["id"] = "../../users"
        bot = Bot([HELLO, message, END]).run()
        assert bot.requests == [] and len(bot.warnings()) == 1


class TestConnection:
    def test_login_asks_for_no_events(self) -> None:
        """Checks: the login message.
        Expected: it sends the token and asks for no events (intents 0).
        """
        bot = Bot([HELLO, END]).run()
        login = bot.gateway.sent[0]
        assert login["op"] == 2 and login["d"]["token"] == TOKEN and login["d"]["intents"] == 0

    def test_the_command_is_registered_once(self) -> None:
        """Checks: two connections, each with READY.
        Expected: the command is registered once, with the bot token and a Japanese description, and
            one info line says /status is ready.
        """
        bot = Bot([HELLO, READY, {"op": 7}], [HELLO, READY, END])
        # Let the first registration end before the second connection.
        wait = bot.wait

        def joined(seconds: float) -> None:
            for thread in threading.enumerate():
                if thread.name == "recslot-bot-answer":
                    thread.join(60)
            wait(seconds)

        bot.bot._wait = joined
        bot.run()
        ((method, url, command, headers),) = bot.requests
        assert (method, url) == ("POST", "https://discord.com/api/v10/applications/42/commands")
        assert command["name"] == "status" and command["description_localizations"]["ja"]
        assert headers["Authorization"] == f"Bot {TOKEN}"
        assert bot.gateway.connections == 2
        assert [e for e in bot.events if e[1] == "info"] == [
            ("Discord の /status に答えられるようになりました", "info")
        ]

    def test_heartbeat(self) -> None:
        """Checks: heartbeat intervals with acks, and a heartbeat that Discord asks for.
        Expected: three heartbeats with the last sequence number.
        """
        ack = {"op": 11}
        bot = Bot([HELLO, READY, "silence", ack, "silence", ack, {"op": 1}, END]).run()
        assert [m for m in bot.gateway.sent if m["op"] == 1] == [{"op": 1, "d": 1}] * 3

    def test_a_dead_connection_is_replaced(self) -> None:
        """Checks: a connection on which nothing arrives, not even an ack, as after the PC slept.
        Expected: a new connection, without a warning.
        """
        # As after the PC slept: nothing arrives any more, not even an error.
        bot = Bot([HELLO, READY, "silence", "silence"], [HELLO, READY, END]).run()
        assert bot.gateway.connections == 2 and bot.warnings() == []

    def test_waits_grow_and_one_warning_comes(self) -> None:
        """Checks: ten connections that fail after login.
        Expected: waits of 5, 10, 20, 40 seconds up to MAX_WAIT, and one warning only.
        """
        bot = Bot(*[[HELLO, READY, OSError("offline")] for _ in range(10)]).run()
        assert [int(w) for w in bot.waits[:4]] == [5, 10, 20, 40]
        assert int(max(bot.waits)) == int(MAX_WAIT)
        assert len(bot.warnings()) == 1 and "offline" in bot.warnings()[0]

    def test_without_a_network_it_tries_again_sooner(self) -> None:
        """Checks: ten connections that fail before reaching Discord.
        Expected: waits of 5, 10, 20, 30 seconds up to OFFLINE_MAX_WAIT, and one warning.
        Notes: nothing reached Discord, so no login of the day was used.
        """
        # Nothing reached Discord, so no login of the day was used.
        bot = Bot(*[[OSError("no network")] for _ in range(10)]).run()
        assert [int(w) for w in bot.waits[:4]] == [5, 10, 20, 30]
        assert int(max(bot.waits)) == int(OFFLINE_MAX_WAIT)
        assert len(bot.warnings()) == 1

    def test_short_connections_do_not_reset_the_wait(self) -> None:
        """Checks: connections that Discord closes at once after login.
        Expected: the waits keep growing.
        Notes: otherwise a connection that drops at once would use up Discord's logins per day.
        """
        # Otherwise a connection that drops at once would use up Discord's logins per day.
        bot = Bot(*[[HELLO, READY, {"op": 9}] for _ in range(4)]).run()
        assert [int(w) for w in bot.waits] == [5, 10, 20, 40]

    def test_a_lasting_connection_resets_it(self) -> None:
        """Checks: a connection that lasted, after two failures.
        Expected: the wait starts again from 5 seconds.
        """
        ack = {"op": 11}
        lasting = [HELLO, READY, *["silence", ack] * 10, {"op": 7}]
        bot = Bot([OSError()], [OSError()], lasting, [END]).run()
        assert [int(w) for w in bot.waits] == [5, 10, 5, 10]

    @pytest.mark.parametrize("code", [4004, 4014])
    def test_a_refused_token_is_not_tried_again(self, code: int) -> None:
        """Checks: Discord closing with 4004 (bad token) or 4014 (intents not allowed).
        Expected: no new try, the state is failed, and the warning asks to check the bot token.
        """
        bot = Bot([HELLO, Closed(code)]).run()
        assert bot.gateway.connections == 1 and bot.waits == []
        assert bot.bot.state is BotState.FAILED
        assert "bot トークンを確かめてください" in bot.warnings()[0]

    def test_the_token_never_appears(self) -> None:
        """Checks: errors whose text holds the token, and the settings' repr.
        Expected: the token is in no event and no repr.
        """
        bot = Bot(*[[HELLO, READY, RuntimeError(f"bad {TOKEN}")] for _ in range(4)], status=401)
        bot.run()
        assert bot.events and TOKEN not in repr(bot.events) + repr(bot.bot.settings)
        assert TOKEN not in repr(BotConfig(TOKEN, OWNER))

    def test_no_id_reaches_the_log(self) -> None:
        """Checks: an error that holds the user ID, another ID and a long token-like part.
        Expected: all are masked with "****" in the log.
        """
        other = "98765432109876543"
        long_token = "t" * 70
        failure = RuntimeError(f"user {OWNER}, message {other}, url /{long_token}/x")
        bot = Bot(*[[HELLO, READY, failure] for _ in range(4)], status=401)
        bot.run()
        shown = repr(bot.events)
        assert bot.events and "****" in shown
        assert all(value not in shown for value in (OWNER, other, long_token))

    def test_close_ends_it(self) -> None:
        """Checks: close() while connected.
        Expected: the bot is off, with no wait.
        """
        bot = Bot([HELLO, READY, lambda: bot.bot.close()])
        bot.run()
        assert bot.bot.state is BotState.OFF and bot.waits == []


class TestRealSocket:
    """The same over a real WebSocket on this PC, with the library that recslot uses."""

    def test_login_answer_and_refusal(self) -> None:
        """Checks: a WebSocket server on this PC that answers one /status, drops the connection,
            then refuses the token.
        Expected: two logins, the answer's two requests, and the state failed.
        Notes: skipped when websockets is not installed.
        """
        client = pytest.importorskip("websockets.sync.client")
        server_module = pytest.importorskip("websockets.sync.server")
        logins: list[dict[str, Any]] = []

        def discord(socket: Any) -> None:
            socket.send(json.dumps(HELLO))
            logins.append(json.loads(socket.recv()))
            if len(logins) == 1:
                socket.send(json.dumps(interaction()))
                answered.wait(60)
                return  # drops the connection
            socket.close(4004, "Authentication failed.")

        answered = threading.Event()
        bot = Bot([], [], [])
        with server_module.serve(discord, "127.0.0.1", 0) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            port = server.socket.getsockname()[1]
            bot.bot._connect = lambda: client.connect(
                f"ws://127.0.0.1:{port}", ping_interval=None, proxy=None
            )
            send = bot.request

            def request(*args: Any) -> tuple[int, bytes]:
                if args[0] == "PATCH":
                    answered.set()
                return send(*args)

            bot.bot._request = request
            bot.run()
            server.shutdown()
        assert [login["op"] for login in logins] == [2, 2]
        assert [request[0] for request in bot.requests] == ["POST", "PATCH"]
        assert bot.bot.state is BotState.FAILED


class TestSettings:
    def test_off_without_a_token(self) -> None:
        """Checks: no token and no user.
        Expected: no bot.
        """
        assert resolve_bot_settings(BotConfig(), {}) is None

    def test_a_user_needs_a_token(self) -> None:
        """Checks: a user ID without a token.
        Expected: BotError saying no token is set.
        """
        with pytest.raises(BotError, match="bot トークンが設定されていません"):
            resolve_bot_settings(BotConfig(user_id=OWNER), {})

    def test_the_environment_wins(self) -> None:
        """Checks: a token in config.toml and in the environment.
        Expected: the environment's token.
        """
        settings = resolve_bot_settings(BotConfig("a.b.c", OWNER), {ENV_BOT_TOKEN: TOKEN})
        assert settings == BotSettings(TOKEN, OWNER)

    def test_a_token_needs_a_user(self) -> None:
        """Checks: a token without a user ID.
        Expected: BotError naming the user ID.
        """
        with pytest.raises(BotError, match="ユーザー ID"):
            resolve_bot_settings(BotConfig(), {ENV_BOT_TOKEN: TOKEN})

    def test_something_else_than_a_token(self) -> None:
        """Checks: a client secret given as the token.
        Expected: BotError, without the value.
        """
        with pytest.raises(BotError) as caught:
            resolve_bot_settings(BotConfig(user_id=OWNER), {ENV_BOT_TOKEN: "client-secret"})
        assert "client-secret" not in str(caught.value)

    @pytest.mark.parametrize("value", [OWNER, int(OWNER)])
    def test_the_config_table(self, value: object) -> None:
        """Checks: [discord_bot] with the user ID as text and as a number.
        Expected: the same BotConfig.
        """
        config = parse_config({"discord_bot": {"user_id": value, "token": TOKEN}})
        assert config.bot == BotConfig(TOKEN, OWNER)

    @pytest.mark.parametrize(
        "table", [{"user_id": "me"}, {"user_id": True}, {"token": "x"}, {"other": 1}, []]
    )
    def test_bad_values(self, table: object) -> None:
        """Checks: a user ID that is not a number, a boolean, a token alone with a bad form, an
            unknown key, and a list.
        Expected: ConfigError naming discord_bot.
        """
        with pytest.raises(ConfigError, match="discord_bot"):
            parse_config({"discord_bot": table})


def test_the_library_cannot_log_the_login(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks: the options connect_gateway gives the WebSocket library.
    Expected: Discord's gateway URL, with a logger that logs nothing.
    Notes: the login message holds the token.
    """
    client = pytest.importorskip("websockets.sync.client")
    options: dict[str, Any] = {}
    monkeypatch.undo()  # the guard against real connections replaced connect_gateway
    monkeypatch.setattr(client, "connect", lambda url, **kw: options.update(url=url, **kw))
    discord_bot.connect_gateway()
    assert options["url"].startswith("wss://gateway.discord.gg/")
    assert not options["logger"].isEnabledFor(50)
