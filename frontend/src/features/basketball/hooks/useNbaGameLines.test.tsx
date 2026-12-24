import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { buildScheduledDetail } from "../lib/testFixtures";
import { useNbaGameLines } from "./useNbaGameLines";

const fetchNbaGameLines = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchNbaGameLines: (...args: unknown[]) => fetchNbaGameLines(...args),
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
  });
}

describe("useNbaGameLines", () => {
  beforeEach(() => {
    fetchNbaGameLines.mockReset();
    fetchNbaGameLines.mockResolvedValue({ books: [] });
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("asks for the Eastern date of kickoff", async () => {
    const detail = buildScheduledDetail({
      kickoff: "2026-12-25T01:00:00Z",
      away: { ...buildScheduledDetail().away, abbrev: "GSW" },
      home: { ...buildScheduledDetail().home, abbrev: "MIL" },
    });
    renderHook(() => useNbaGameLines(detail), { wrapper });
    await flushPromises();
    expect(fetchNbaGameLines).toHaveBeenCalledWith({
      date: "2026-12-24",
      away: "GSW",
      home: "MIL",
    });
  });

  it("does not request lines when kickoff is missing", async () => {
    renderHook(() => useNbaGameLines(buildScheduledDetail({ kickoff: null })), {
      wrapper,
    });
    await flushPromises();
    expect(fetchNbaGameLines).not.toHaveBeenCalled();
  });

  it("refetches every 60 seconds while scheduled and stops once final", async () => {
    const scheduled = buildScheduledDetail({
      kickoff: "2026-12-25T01:00:00Z",
    });
    const { rerender } = renderHook(
      ({ detail }) => useNbaGameLines(detail),
      { wrapper, initialProps: { detail: scheduled } },
    );
    await flushPromises();
    expect(fetchNbaGameLines).toHaveBeenCalledTimes(1);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    await flushPromises();
    expect(fetchNbaGameLines.mock.calls.length).toBeGreaterThan(1);

    const callsAfterLivePoll = fetchNbaGameLines.mock.calls.length;
    rerender({
      detail: { ...scheduled, status: "final" },
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000);
    });
    await flushPromises();
    expect(fetchNbaGameLines.mock.calls.length).toBe(callsAfterLivePoll);
  });

  it("refetches once when a scheduled game goes live", async () => {
    const scheduled = buildScheduledDetail({
      kickoff: "2026-12-25T01:00:00Z",
    });
    const { rerender } = renderHook(
      ({ detail }) => useNbaGameLines(detail),
      { wrapper, initialProps: { detail: scheduled } },
    );
    await flushPromises();
    expect(fetchNbaGameLines).toHaveBeenCalledTimes(1);

    rerender({ detail: { ...scheduled, status: "live" } });
    await flushPromises();
    expect(fetchNbaGameLines.mock.calls.length).toBeGreaterThan(1);
  });
});
