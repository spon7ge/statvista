import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useNbaKalshiPrediction } from "./useNbaKalshiPrediction";

const fetchNbaKalshiPrediction = vi.fn();
const MAX_TIMEOUT_MS = 2_147_483_647;

vi.mock("@/shared/lib/api", () => ({
  fetchNbaKalshiPrediction: (...args: unknown[]) =>
    fetchNbaKalshiPrediction(...args),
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

describe("useNbaKalshiPrediction", () => {
  beforeEach(() => {
    fetchNbaKalshiPrediction.mockReset();
    fetchNbaKalshiPrediction.mockResolvedValue({
      espn_event_id: "401910179",
      source_label: "Kalshi",
      kickoff: "2026-12-24T00:30:00Z",
      as_of: "2026-12-22T21:21:00Z",
      away_win_pct: 74,
      home_win_pct: 26,
      timeline: [{ ts: 1766000000, away_win_pct: 74, home_win_pct: 26 }],
      period_markers: [],
      unavailable_reason: null,
    });
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("stops polling at kickoff even if the preview opened more than 25 days earlier", async () => {
    const openedAt = new Date("2026-11-20T00:00:00Z");
    const kickoffMs = openedAt.getTime() + 30 * 24 * 60 * 60 * 1000;
    vi.setSystemTime(openedAt);

    const { result } = renderHook(
      () =>
        useNbaKalshiPrediction({
          espnEventId: "401910179",
          kickoff: new Date(kickoffMs).toISOString(),
          status: "scheduled",
          enabled: true,
        }),
      { wrapper },
    );

    await flushPromises();
    await flushPromises();
    expect(fetchNbaKalshiPrediction).toHaveBeenCalled();
    expect(result.current.isSuccess).toBe(true);
    expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    await flushPromises();
    expect(fetchNbaKalshiPrediction.mock.calls.length).toBeGreaterThan(1);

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
    const callsAfterKickoff = fetchNbaKalshiPrediction.mock.calls.length;

    await act(async () => {
      await vi.advanceTimersByTimeAsync(180_000);
    });
    await flushPromises();
    expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(callsAfterKickoff);
  });

  it("keeps polling after kickoff while the game is live", async () => {
    vi.useFakeTimers();
    renderHook(
      () =>
        useNbaKalshiPrediction({
          espnEventId: "401910179",
          kickoff: "2026-12-24T00:30:00Z",
          status: "live",
        }),
      { wrapper },
    );
    await flushPromises();
    expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    expect(fetchNbaKalshiPrediction.mock.calls.length).toBeGreaterThan(1);
  });

  it("does not poll a final game", async () => {
    vi.useFakeTimers();
    renderHook(
      () =>
        useNbaKalshiPrediction({
          espnEventId: "401910179",
          kickoff: "2026-12-24T00:30:00Z",
          status: "final",
        }),
      { wrapper },
    );
    await flushPromises();
    const calls = fetchNbaKalshiPrediction.mock.calls.length;
    await act(async () => {
      await vi.advanceTimersByTimeAsync(180_000);
    });
    expect(fetchNbaKalshiPrediction).toHaveBeenCalledTimes(calls);
  });
});
