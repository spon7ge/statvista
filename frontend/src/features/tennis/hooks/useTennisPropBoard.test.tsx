import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  TENNIS_PROP_BOARD_STALE_MS,
  prefetchTennisPropBoard,
  tennisPropBoardQueryKey,
  useTennisPropBoard,
} from "./useTennisPropBoard";

const fetchTennisPropBoard = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchTennisPropBoard: (...args: unknown[]) => fetchTennisPropBoard(...args),
}));

function wrapper(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
  };
}

describe("useTennisPropBoard", () => {
  beforeEach(() => {
    fetchTennisPropBoard.mockReset();
    fetchTennisPropBoard.mockResolvedValue({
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
    const { result } = renderHook(() => useTennisPropBoard(), {
      wrapper: wrapper(client),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));

    expect(fetchTennisPropBoard).toHaveBeenCalledWith("prizepicks");
    const query = client.getQueryCache().find({
      queryKey: tennisPropBoardQueryKey("prizepicks"),
    });
    expect(query?.options.staleTime).toBe(TENNIS_PROP_BOARD_STALE_MS);
  });

  it("prefetches the default PrizePicks board", async () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    await prefetchTennisPropBoard(client);

    expect(fetchTennisPropBoard).toHaveBeenCalledWith("prizepicks");
  });
});
