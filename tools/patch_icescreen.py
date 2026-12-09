"""Apply the HID notification recovery patch to a pinned IceScreenTouch checkout."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil


IMPORT = "using Windows.Devices.Bluetooth.GenericAttributeProfile;"
IMPORT_REPLACEMENT = (
    IMPORT + "\nusing Windows.Foundation;"
)
SLOW_CONSTANT = "    private static readonly TimeSpan SlowNotify = TimeSpan.FromMilliseconds(500);"
STALL_CONSTANT = (
    SLOW_CONSTANT
    + "\n"
    + "    // The negotiated BLE supervision timeout in the failing session was 2 seconds. A longer pending HID\n"
    + "    // notification cannot serve an interactive gesture; cancel it and allow the existing one-retry path to\n"
    + "    // send the latest report instead of leaving this client's HID stream busy for tens of seconds.\n"
    + "    private static readonly TimeSpan StalledNotify = TimeSpan.FromSeconds(2);"
)
START_NOTIFY_OLD = """        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        var task = ch.NotifyValueAsync(payload.AsBuffer(), client).AsTask();
        state.Pending = task;
        // Synchronously, before the sender's own await resumes (it was registered first): a failure must set Missed
        // before the next report's TakeNewTarget can switch away from this device and leave its lift unsent.
        // OnNotified is quick (the resend itself runs on the thread pool).
        _ = task.ContinueWith(t => OnNotified(t, ch, reportId, client, state, started), CancellationToken.None, TaskContinuationOptions.ExecuteSynchronously, TaskScheduler.Default);
        return task;"""
START_NOTIFY_NEW = """        var started = System.Diagnostics.Stopwatch.GetTimestamp();
        var operation = ch.NotifyValueAsync(payload.AsBuffer(), client);
        var task = operation.AsTask();
        state.Pending = task;
        // WinRT can leave a notification pending long after the BLE link has stopped delivering reports. Cancel only
        // after the negotiated link supervision window; OnNotified then uses the normal bounded retry path.
        _ = CancelStalledNotifyAsync(operation, task, state);
        // Synchronously, before the sender's own await resumes (it was registered first): a failure must set Missed
        // before the next report's TakeNewTarget can switch away from this device and leave its lift unsent.
        // OnNotified is quick (the resend itself runs on the thread pool).
        _ = task.ContinueWith(t => OnNotified(t, ch, reportId, client, state, started), CancellationToken.None, TaskContinuationOptions.ExecuteSynchronously, TaskScheduler.Default);
        return task;"""
ON_NOTIFIED_MARKER = "    private void OnNotified(Task<GattClientNotificationResult> task, GattLocalCharacteristic ch, byte reportId, GattSubscribedClient client, ClientState state, long started)"
WATCHDOG_METHOD = """    private async Task CancelStalledNotifyAsync(
        IAsyncOperation<GattClientNotificationResult> operation,
        Task<GattClientNotificationResult> pending,
        ClientState state)
    {
        try
        {
            var cancelled = await PendingNotifyWatchdog.CancelIfPendingAsync(pending, StalledNotify, () =>
            {
                // Preserve the latest state for the existing resend path, including a neutral finger-up report.
                if (state.Retries < MaxRetries)
                {
                    state.Missed = true;
                }

                operation.Cancel();
            }).ConfigureAwait(false);

            if (cancelled)
            {
                _log($"notify {LogPrivacy.LogId(state.DeviceId)}: pending beyond {StalledNotify.TotalSeconds:0}s; cancellation requested to recover HID input");
            }
        }
        catch (Exception ex) when (ex is COMException or InvalidOperationException or ObjectDisposedException)
        {
            _log($"cancel stalled notify {LogPrivacy.LogId(state.DeviceId)}: {ex.Message}");
        }
    }

"""


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one {label} anchor, found {count}")
    return text.replace(old, new, 1)


def apply(root: Path) -> None:
    ble = root / "src/IceScreenTouch.Ble/HidPeripheral.cs"
    text = ble.read_text(encoding="utf-8-sig")
    text = replace_once(text, IMPORT, IMPORT_REPLACEMENT, "WinRT import")
    text = replace_once(text, SLOW_CONSTANT, STALL_CONSTANT, "notification timeout constant")
    text = replace_once(text, START_NOTIFY_OLD, START_NOTIFY_NEW, "notification start")
    text = replace_once(text, ON_NOTIFIED_MARKER, WATCHDOG_METHOD + ON_NOTIFIED_MARKER, "notification completion")
    ble.write_text(text, encoding="utf-8-sig", newline="\n")

    core = root / "src/IceScreenTouch.Core/PendingNotifyWatchdog.cs"
    tests = root / "tests/IceScreenTouch.Core.Tests/PendingNotifyWatchdogTests.cs"
    core.parent.mkdir(parents=True, exist_ok=True)
    tests.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).parent / "icescreen-patch/PendingNotifyWatchdog.cs", core)
    shutil.copyfile(Path(__file__).parent / "icescreen-patch/PendingNotifyWatchdogTests.cs", tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ice_screen_source", type=Path)
    apply(parser.parse_args().ice_screen_source)

