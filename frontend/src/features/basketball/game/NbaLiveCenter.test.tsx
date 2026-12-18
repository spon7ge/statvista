import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaLiveCenter } from "./NbaLiveCenter";

describe("NbaLiveCenter", () => {
  it("renders the NBA in-game shell and broadcast header", () => {
    const detail = buildGameDetailFixture({ league: "nba", status: "live" });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <NbaLiveCenter detail={detail} />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByTestId("nba-live-center")).toBeInTheDocument();
    expect(screen.getByTestId("nba-broadcast-header")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByTestId("wnba-live-center")).not.toBeInTheDocument();
  });
});
