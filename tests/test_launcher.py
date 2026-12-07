import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import launcher


class LauncherTests(unittest.TestCase):
    def test_tasklist_process_detection_matches_executable_names(self):
        output='"IceScreenTouch.exe","1234","Console","1","10,000 K"\n'

        self.assertTrue(launcher._tasklist_has_process(output, ("IceScreenTouch.exe",)))
        self.assertFalse(launcher._tasklist_has_process(output, ("5KPlayer.exe",)))

    def test_existing_companion_processes_are_reused(self):
        with patch("launcher._process_running", return_value=True), \
             patch("launcher._launch") as launch:
            notes = launcher.start_companions()

        self.assertEqual(launch.call_count, 0)
        self.assertIn("IceScreen Touch is already running", notes)
        self.assertIn("AirPlay receiver is already running", notes)

    def test_missing_companions_are_opened_when_paths_are_found(self):
        ice = Path("IceScreenTouch.exe")
        receiver = Path("5KPlayer.exe")
        with patch("launcher._process_running", side_effect=(False, False)), \
             patch("launcher._existing_executable", side_effect=(ice, receiver)), \
             patch("launcher._launch") as launch:
            notes = launcher.start_companions()

        self.assertEqual([call.args[0] for call in launch.call_args_list], [ice, receiver])
        self.assertIn("Opened IceScreen Touch", notes)
        self.assertIn("Opened the AirPlay receiver", notes)

    def test_custom_paths_can_be_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "companions.json"
            with patch("launcher.settings_path", return_value=settings):
                launcher.save_companion_path("icescreentouch", "D:/Tools/IceScreenTouch.exe")
                self.assertEqual(
                    launcher._configured_path("icescreentouch"),
                    Path("D:/Tools/IceScreenTouch.exe"),
                )


if __name__ == "__main__":
    unittest.main()

