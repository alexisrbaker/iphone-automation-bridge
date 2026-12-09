import tempfile
import unittest
from pathlib import Path

from tools.patch_icescreen import apply


HID_SOURCE = """using Windows.Devices.Bluetooth.GenericAttributeProfile;

    private static readonly TimeSpan SlowNotify = TimeSpan.FromMilliseconds(500);

    private Task<GattClientNotificationResult> StartNotify(GattLocalCharacteristic ch, byte reportId, GattSubscribedClient client, ClientState state, byte[] payload)
    {
        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        var task = ch.NotifyValueAsync(payload.AsBuffer(), client).AsTask();
        state.Pending = task;
        // Synchronously, before the sender's own await resumes (it was registered first): a failure must set Missed
        // before the next report's TakeNewTarget can switch away from this device and leave its lift unsent.
        // OnNotified is quick (the resend itself runs on the thread pool).
        _ = task.ContinueWith(t => OnNotified(t, ch, reportId, client, state, started), CancellationToken.None, TaskContinuationOptions.ExecuteSynchronously, TaskScheduler.Default);
        return task;
    }

    private void OnNotified(Task<GattClientNotificationResult> task, GattLocalCharacteristic ch, byte reportId, GattSubscribedClient client, ClientState state, long started)
"""


class IceScreenPatchTests(unittest.TestCase):
    def test_patch_adds_cancellable_watchdog_and_runtime_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hid = root / "src/IceScreenTouch.Ble/HidPeripheral.cs"
            hid.parent.mkdir(parents=True)
            hid.write_text(HID_SOURCE, encoding="utf-8")

            apply(root)

            patched = hid.read_text(encoding="utf-8-sig")
            self.assertIn("StalledNotify = TimeSpan.FromSeconds(2)", patched)
            self.assertIn("operation.Cancel();", patched)
            self.assertIn("state.Missed = true;", patched)
            self.assertLess(patched.index("CancelStalledNotifyAsync(operation, task, state)"), patched.index("OnNotified(t, ch"))
            self.assertTrue((root / "src/IceScreenTouch.Core/PendingNotifyWatchdog.cs").is_file())
            self.assertTrue((root / "tests/IceScreenTouch.Core.Tests/PendingNotifyWatchdogTests.cs").is_file())

    def test_patch_refuses_unknown_source_instead_of_silently_mispatching(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hid = root / "src/IceScreenTouch.Ble/HidPeripheral.cs"
            hid.parent.mkdir(parents=True)
            hid.write_text("different source revision", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "WinRT import"):
                apply(root)


if __name__ == "__main__":
    unittest.main()

