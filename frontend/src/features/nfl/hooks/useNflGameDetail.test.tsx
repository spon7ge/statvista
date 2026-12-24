import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useNflGameDetail } from "./useNflGameDetail";

const fetchNflGameDetail = vi.fn();

vi.mock("@/shared/lib/api", () => ({
  fetchNflGameDetail: (...args: unknown[]) => fetchNflGameDetail(...args),
}));

function createWrapper(client = new QueryClient({
  defaultOptions: { queries: { retry: false } },
})) {
  return function wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
  };
}

describe("useNflGameDetail", () => {
  beforeEach(() => {
    fetchNflGameDetail.mockReset();
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("polls live games every 8 seconds", async () => {
    fetchNflGameDetail.mockResolvedValue({ status: "live" });
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    const { result } = renderHook(() => useNflGameDetail("401810001"), {
      wrapper: createWrapper(client),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.shouldPoll).toBe(true);
    const query = client.getQueryCache().find({
      queryKey: ["nfl", "game", "401810001"],
    });
    expect(query).toBeDefined();
    const interval = query!.options.refetchInterval;
    expect(
      typeof interval === "function" ? interval(query!) : interval,
    ).toBe(8_000);
  });

  it("disables polling when final", async () => {
    fetchNflGameDetail.mockResolvedValue({ status: "final" });

    const { result } = renderHook(() => useNflGameDetail("401810001"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.shouldPoll).toBe(false);
  });
});
