import queue
import sys
import types
import unittest
from unittest.mock import patch
from PIL import Image

from player import (
    connect_and_play, new_round_ready, restart_label_visible, restart_round,
    touch_link_ready,
)


class FakePhone:
    def __init__(self, error=None):
        self.error = error
        self.taps = []
        self.text_queries = []

    def tap_text(self, text, **kwargs):
        self.taps.append((text, kwargs))
        if self.error:
            raise self.error

    def find_text(self, text, **kwargs):
        self.text_queries.append((text, kwargs))
        return [text]


class FakeStop:
    def is_set(self):
        return False

    def wait(self, seconds):
        return False


class RestartRoundTests(unittest.TestCase):
    def test_touch_link_readiness_uses_subscription_state(self):
        class Device:
            def __init__(self, subscribed):
                self.subscribed = subscribed

        class Status:
            def __init__(self, *devices):
                self.devices = devices

        class Phone:
            def __init__(self, status):
                self.status = status

            def get_status(self):
                return self.status

        self.assertFalse(touch_link_ready(Phone(Status(Device(False)))))
        self.assertTrue(touch_link_ready(Phone(Status(Device(False), Device(True)))))

    def test_live_mode_taps_the_unique_new_round_label(self):
        phone = FakePhone()
        events = queue.Queue()

        self.assertTrue(restart_round(phone, True, events))
        self.assertEqual(phone.taps, [("Start new round", {"select": "unique"})])
        self.assertIn("Started a new round", events.get_nowait())

    def test_preview_mode_never_touches_the_phone(self):
        phone = FakePhone()
        events = queue.Queue()

        self.assertFalse(restart_round(phone, False, events))
        self.assertEqual(phone.taps, [])
        self.assertIn("Enable live swipes", events.get_nowait())

    def test_missing_button_stops_without_repeating_a_tap(self):
        phone = FakePhone(RuntimeError("button not found"))
        events = queue.Queue()

        self.assertFalse(restart_round(phone, True, events))
        self.assertEqual(len(phone.taps), 1)
        self.assertIn("was not pressed", events.get_nowait())

    def test_changed_settled_board_starts_the_fresh_round_even_if_label_persists(self):
        previous = [["a", "b"], ["c", "d"]]
        current = [["a", "b"], ["c", "e"]]

        with patch("player.board_is_complete", return_value=True), \
             patch("player.matches", return_value=set()):
            self.assertTrue(new_round_ready(current, previous, True))

    def test_repeated_board_waits_while_restart_label_is_visible(self):
        board = [["a", "b"], ["c", "d"]]

        with patch("player.board_is_complete", return_value=True), \
             patch("player.matches", return_value=set()):
            self.assertFalse(new_round_ready(board, board, True))
            self.assertTrue(new_round_ready(board, board, False))

    def test_restart_label_query_uses_supported_contains_match_mode(self):
        phone = FakePhone()

        self.assertTrue(restart_label_visible(phone))
        self.assertEqual(
            phone.text_queries,
            [("Start new round", {"match": "contains"})],
        )

    def test_connect_starts_the_bot_directly_when_phone_capture_is_ready(self):
        class Screenshot:
            def to_pil(self):
                return Image.new("RGB", (479, 1033))

        client_counts = {"opened": 0}

        class Client:
            def __enter__(self):
                client_counts["opened"] += 1
                return self

            def __exit__(self, *_):
                return False

            def screenshot(self, **_):
                return Screenshot()

        fake_module = types.SimpleNamespace(Client=Client)
        events = queue.Queue()
        with patch.dict(sys.modules, {"icescreentouch": fake_module}), \
             patch("player.start_companions") as launch, \
             patch("player.worker") as run_bot:
            connect_and_play(FakeStop(), events, True)

        launch.assert_not_called()
        run_bot.assert_called_once()
        self.assertEqual(client_counts["opened"], 1)

    def test_connect_launches_companions_after_initial_connection_failure(self):
        class Screenshot:
            def to_pil(self):
                return Image.new("RGB", (479, 1033))

        attempts = {"count": 0}

        class Client:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def screenshot(self, **_):
                attempts["count"] += 1
                if attempts["count"] == 1:
                    raise RuntimeError("API not ready")
                return Screenshot()

        fake_module = types.SimpleNamespace(Client=Client)
        events = queue.Queue()
        with patch.dict(sys.modules, {"icescreentouch": fake_module}), \
             patch("player.start_companions", return_value=["Opened companion apps"]) as launch, \
             patch("player.worker") as run_bot:
            connect_and_play(FakeStop(), events, True)

        launch.assert_called_once()
        run_bot.assert_called_once()
        messages = []
        while not events.empty():
            messages.append(events.get_nowait())
        self.assertIn("Opened companion apps", messages)

    def test_connect_recreates_client_after_transient_session_failure(self):
        class Screenshot:
            def to_pil(self):
                return Image.new("RGB", (479, 1033))

        clients = {"opened": 0}

        class Client:
            def __enter__(self):
                clients["opened"] += 1
                return self

            def __exit__(self, *_):
                return False

            def screenshot(self, **_):
                return Screenshot()

        fake_module = types.SimpleNamespace(Client=Client)
        events = queue.Queue()
        with patch.dict(sys.modules, {"icescreentouch": fake_module}), \
             patch("player.start_companions", return_value=[]), \
             patch("player.worker", side_effect=[ConnectionError("temporary"), None]) as run_bot:
            connect_and_play(FakeStop(), events, True)

        self.assertEqual(clients["opened"], 2)
        self.assertEqual(run_bot.call_count, 2)
        self.assertIn("IceScreen session interrupted; reconnecting automatically", list(events.queue))


if __name__ == "__main__":
    unittest.main()


