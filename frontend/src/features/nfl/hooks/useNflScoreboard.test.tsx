import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useNflScoreboard } from "./useNflScoreboard";

vi.mock("@/shared/lib/matchupSlateDate", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/shared/lib/matchupSlateDate")>();
  return { ...actual, slateEtDate: () => "2026-12-20" };
});

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe("useNflScoreboard", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          date: "2026-12-20",
          fetched_at: "",
          games: [{ id: "espn-1", league: "nfl" }],
        }),
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("loads today's NFL scoreboard", async () => {
    const { result } = renderHook(() => useNflScoreboard("2026-12-20"), {
      wrapper,
    });
    await waitFor(() => expect(result.current.games).toHaveLength(1));
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/nfl/scoreboard/today"),
      expect.any(Object),
    );
  });

  it("does not fetch the scoreboard when disabled", async () => {
    renderHook(() => useNflScoreboard("2026-12-20", { enabled: false }), {
      wrapper,
    });
    await Promise.resolve();
    expect(fetch).not.toHaveBeenCalled();
  });
});
