import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  NFL_PROP_BOARD_STALE_MS,
  nflPropBoardQueryKey,
  prefetchNflPropBoard,
  useNflPropBoard,
} from "./useNflPropBoard";

const fetchNflPropBoard = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchNflPropBoard: (...args: unknown[]) => fetchNflPropBoard(...args),
}));

function wrapper(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
  };
}

describe("useNflPropBoard", () => {
  beforeEach(() => {
    fetchNflPropBoard.mockReset();
    fetchNflPropBoard.mockResolvedValue({
      as_of: "2026-12-17T00:00:00Z",
      warnings: [],
      rows: [],
    });
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("defaults to the prizepicks query key", async () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { result } = renderHook(() => useNflPropBoard(), {
      wrapper: wrapper(client),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(fetchNflPropBoard).toHaveBeenCalledWith("prizepicks");
    const query = client.getQueryCache().find({
      queryKey: nflPropBoardQueryKey("prizepicks"),
    });
    expect(query?.options.staleTime).toBe(NFL_PROP_BOARD_STALE_MS);
  });

  it("prefetches the default PrizePicks board", async () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    await prefetchNflPropBoard(client);

    expect(fetchNflPropBoard).toHaveBeenCalledWith("prizepicks");
  });
});
