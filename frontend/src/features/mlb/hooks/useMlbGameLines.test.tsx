import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mlbScheduledDetail } from "../lib/testFixtures";
import { useMlbGameLines } from "./useMlbGameLines";

const fetchMlbGameLines = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchMlbGameLines: (...args: unknown[]) => fetchMlbGameLines(...args),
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

describe("useMlbGameLines", () => {
  beforeEach(() => {
    fetchMlbGameLines.mockReset();
    fetchMlbGameLines.mockResolvedValue({ books: [] });
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("asks for the Eastern date of first pitch", async () => {
    renderHook(
      () =>
        useMlbGameLines({
          ...mlbScheduledDetail,
          startTime: "2026-10-02T00:00:00Z",
          away: { ...mlbScheduledDetail.away, abbrev: "PHI" },
          home: { ...mlbScheduledDetail.home, abbrev: "ATL" },
        }),
      { wrapper },
    );
    await flushPromises();
    expect(fetchMlbGameLines).toHaveBeenCalledWith({
      date: "2026-10-01",
      away: "PHI",
      home: "ATL",
    });
  });
});
