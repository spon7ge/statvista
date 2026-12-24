import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { buildNflGameDetailFixture } from "../game/testFixtures";
import { useNflGameLines } from "./useNflGameLines";

const fetchNflGameLines = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchNflGameLines: (...args: unknown[]) => fetchNflGameLines(...args),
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

describe("useNflGameLines", () => {
  beforeEach(() => {
    fetchNflGameLines.mockReset();
    fetchNflGameLines.mockResolvedValue({ books: [] });
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("asks for the Eastern date of kickoff", async () => {
    const detail = buildNflGameDetailFixture({
      status: "scheduled",
      kickoff: "2026-12-25T01:00:00Z",
      away: { ...buildNflGameDetailFixture().away, abbrev: "HOU" },
      home: { ...buildNflGameDetailFixture().home, abbrev: "PHI" },
    });
    renderHook(() => useNflGameLines(detail), { wrapper });
    await flushPromises();
    expect(fetchNflGameLines).toHaveBeenCalledWith({
      date: "2026-12-24",
      away: "HOU",
      home: "PHI",
    });
  });
});
