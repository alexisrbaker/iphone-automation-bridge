import queue
import unittest
from unittest.mock import patch

from player import new_round_ready, restart_label_visible, restart_round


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


class RestartRoundTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()


