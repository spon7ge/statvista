import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useWnbaKalshiPrediction } from "./useWnbaKalshiPrediction";

const fetchWnbaKalshiPrediction = vi.fn();
const MAX_TIMEOUT_MS = 2_147_483_647;

vi.mock("@/shared/lib/api", () => ({
  fetchWnbaKalshiPrediction: (...args: unknown[]) =>
    fetchWnbaKalshiPrediction(...args),
}));

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

async function flushPromises() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
    await vi.advanceTimersByTimeAsync(0);
  });
}

describe("useWnbaKalshiPrediction", () => {
  beforeEach(() => {
    fetchWnbaKalshiPrediction.mockReset();
    fetchWnbaKalshiPrediction.mockResolvedValue({
      espn_event_id: "401857099",
      source_label: "Kalshi",
      kickoff: "2026-07-30T23:00:00Z",
      as_of: "2026-07-29T21:21:00Z",
      away_win_pct: 74,
      home_win_pct: 26,
      timeline: [{ ts: 1753900000, away_win_pct: 74, home_win_pct: 26 }],
      period_markers: [],
      unavailable_reason: null,
    });
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("stops polling at kickoff even if the preview opened more than 25 days earlier", async () => {
    const openedAt = new Date("2026-06-20T00:00:00Z");
    const kickoffMs = openedAt.getTime() + 30 * 24 * 60 * 60 * 1000;
    vi.setSystemTime(openedAt);

    const { result } = renderHook(
      () =>
        useWnbaKalshiPrediction({
          espnEventId: "401857099",
          kickoff: new Date(kickoffMs).toISOString(),
          status: "scheduled",
          enabled: true,
        }),
      { wrapper },
    );

    await flushPromises();
    await flushPromises();
    expect(fetchWnbaKalshiPrediction).toHaveBeenCalled();
    expect(result.current.isSuccess).toBe(true);
    expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    await flushPromises();
    expect(fetchWnbaKalshiPrediction.mock.calls.length).toBeGreaterThan(1);

    vi.setSystemTime(openedAt.getTime() + MAX_TIMEOUT_MS);
    await act(async () => {
      await vi.runOnlyPendingTimersAsync();
    });
    await flushPromises();

    vi.setSystemTime(kickoffMs + 1_000);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(180_000);
    });
    await flushPromises();
    const callsAfterKickoff = fetchWnbaKalshiPrediction.mock.calls.length;

    await act(async () => {
      await vi.advanceTimersByTimeAsync(180_000);
    });
    await flushPromises();
    expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(callsAfterKickoff);
  });

  it("keeps polling after kickoff while the game is live", async () => {
    vi.useFakeTimers();
    renderHook(
      () =>
        useWnbaKalshiPrediction({
          espnEventId: "401857099",
          kickoff: "2026-07-30T23:00:00Z",
          status: "live",
        }),
      { wrapper },
    );
    await flushPromises();
    expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    expect(fetchWnbaKalshiPrediction.mock.calls.length).toBeGreaterThan(1);
  });

  it("does not poll a final game", async () => {
    vi.useFakeTimers();
    renderHook(
      () =>
        useWnbaKalshiPrediction({
          espnEventId: "401857099",
          kickoff: "2026-07-30T23:00:00Z",
          status: "final",
        }),
      { wrapper },
    );
    await flushPromises();
    const calls = fetchWnbaKalshiPrediction.mock.calls.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(180_000);
    });
    expect(fetchWnbaKalshiPrediction).toHaveBeenCalledTimes(calls);
  });
});
