import queue
import unittest

from player import restart_round


class FakePhone:
    def __init__(self, error=None):
        self.error = error
        self.taps = []

    def tap_text(self, text, **kwargs):
        self.taps.append((text, kwargs))
        if self.error:
            raise self.error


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


if __name__ == "__main__":
    unittest.main()