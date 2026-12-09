// Copyright (c) 2026 Shin-plaster
// SPDX-License-Identifier: MIT

namespace IceScreenTouch.Core;

/// <summary>Bounds the time a BLE HID report can block later input reports.</summary>
public static class PendingNotifyWatchdog
{
    /// <summary>
    /// Calls <paramref name="cancel"/> if <paramref name="operation"/> is still pending after
    /// <paramref name="timeout"/>. The original operation remains observed by its own completion handler.
    /// </summary>
    public static async Task<bool> CancelIfPendingAsync(Task operation, TimeSpan timeout, Action cancel)
    {
        ArgumentNullException.ThrowIfNull(operation);
        ArgumentNullException.ThrowIfNull(cancel);
        ArgumentOutOfRangeException.ThrowIfLessThanOrEqual(timeout, TimeSpan.Zero);

        var delay = Task.Delay(timeout);
        if (await Task.WhenAny(operation, delay).ConfigureAwait(false) == operation || operation.IsCompleted)
        {
            return false;
        }

        cancel();
        return true;
    }
}

