// Copyright (c) 2026 Shin-plaster
// SPDX-License-Identifier: MIT

using IceScreenTouch.Core;

namespace IceScreenTouch.Core.Tests;

public sealed class PendingNotifyWatchdogTests
{
    [Fact]
    public async Task CancelsAnOperationThatOutlivesItsDeadline()
    {
        var operation = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var cancelCalls = 0;

        var cancelled = await PendingNotifyWatchdog.CancelIfPendingAsync(
            operation.Task,
            TimeSpan.FromMilliseconds(20),
            () => cancelCalls++);

        Assert.True(cancelled);
        Assert.Equal(1, cancelCalls);
    }

    [Fact]
    public async Task DoesNotCancelAnOperationThatCompletesFirst()
    {
        var operation = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var cancelCalls = 0;
        var watchdog = PendingNotifyWatchdog.CancelIfPendingAsync(
            operation.Task,
            TimeSpan.FromSeconds(2),
            () => cancelCalls++);

        operation.SetResult();

        Assert.False(await watchdog);
        Assert.Equal(0, cancelCalls);
    }

    [Fact]
    public async Task CancellationDoesNotMaskTheOriginalTaskCompletion()
    {
        var operation = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var watchdog = PendingNotifyWatchdog.CancelIfPendingAsync(
            operation.Task,
            TimeSpan.FromMilliseconds(20),
            () => operation.TrySetCanceled());

        Assert.True(await watchdog);
        await Assert.ThrowsAnyAsync<TaskCanceledException>(async () => await operation.Task);
    }
}

