import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useNflTeamPreview } from "./useNflTeamPreview";

const fetchNflTeamPreview = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchNflTeamPreview: (...args: unknown[]) => fetchNflTeamPreview(...args),
}));

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

describe("useNflTeamPreview", () => {
  beforeEach(() => {
    fetchNflTeamPreview.mockReset();
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("does not fetch when the event id is empty or the query is disabled", () => {
    const { result: emptyId } = renderHook(
      () => useNflTeamPreview({ espnEventId: "", side: "away" }),
      { wrapper },
    );
    expect(emptyId.current.fetchStatus).toBe("idle");

    const { result: disabled } = renderHook(
      () =>
        useNflTeamPreview({
          espnEventId: "401873140",
          side: "home",
          enabled: false,
        }),
      { wrapper },
    );
    expect(disabled.current.fetchStatus).toBe("idle");
    expect(fetchNflTeamPreview).not.toHaveBeenCalled();
  });

  it("fetches the requested NFL team preview", async () => {
    fetchNflTeamPreview.mockResolvedValue({
      side: "away",
      team: {
        id: "34",
        abbrev: "HOU",
        name: "Houston Texans",
        logo_url: null,
      },
      leaders: [],
      roster: [],
    });

    const { result } = renderHook(
      () =>
        useNflTeamPreview({
          espnEventId: "401873140",
          side: "away",
        }),
      { wrapper },
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(fetchNflTeamPreview).toHaveBeenCalledWith({
      espnEventId: "401873140",
      side: "away",
    });
  });
});
