import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { NbaFinalCenter } from "./NbaFinalCenter";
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

  it("shows this game's PTS, AST, and REB leaders on the summary", async () => {
    const user = userEvent.setup();
    const detail = buildGameDetailFixture({
      league: "nba",
      status: "live",
      boxScore: {
        columns: ["MIN", "PTS", "REB", "AST"],
        away: [
          {
            name: "Stephen Curry",
            didNotPlay: false,
            values: ["32", "18", "4", "11"],
            espnAthleteId: "3975",
          },
        ],
        home: [
          {
            name: "Kevin Durant",
            didNotPlay: false,
            values: ["36", "31", "7", "4"],
            espnAthleteId: "3202",
          },
        ],
      },
    });

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <NbaLiveCenter detail={detail} />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const summary = screen.getByRole("tabpanel", { name: "Summary" });
    expect(summary).toContainElement(screen.getByRole("heading", { name: "Top Performers" }));
    expect(screen.getByTestId("nba-top-performer-card-pts")).toHaveTextContent("Durant");
    expect(screen.getByTestId("nba-top-performer-card-pts")).toHaveTextContent("31");
    expect(screen.getByTestId("nba-top-performer-card-ast")).toHaveTextContent("Curry");
    expect(screen.getByTestId("nba-top-performer-card-ast")).toHaveTextContent("11");
    expect(screen.getByTestId("nba-top-performer-card-reb")).toHaveTextContent("Durant");
    expect(screen.getByTestId("nba-top-performer-card-reb")).toHaveTextContent("7");

    await user.click(screen.getByRole("tab", { name: "Box" }));
    expect(screen.queryByRole("heading", { name: "Top Performers" })).not.toBeInTheDocument();
  });

  it("leads the final summary with top performers and the win probability chart", () => {
    const detail = buildGameDetailFixture({
      league: "nba",
      status: "final",
      statusLabel: "Final",
      boxScore: {
        columns: ["PTS", "AST", "REB"],
        away: [
          {
            name: "Stephen Curry",
            didNotPlay: false,
            values: ["30", "8", "5"],
          },
        ],
        home: [],
      },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/?tab=summary"]}>
          <NbaFinalCenter detail={detail} />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    const summary = screen.getByRole("tabpanel", { name: "Summary" });
    const performers = screen.getByRole("heading", { name: "Top Performers" });
    const winProb = screen.getByTestId("wp-live-status");
    const shotChart = screen.getByText("Shot chart");
    expect(summary).toContainElement(performers);
    expect(screen.getByTestId("nba-top-performer-card-pts")).toHaveTextContent("Curry");
    expect(screen.getByTestId("nba-top-performer-card-pts")).toHaveTextContent("30");
    expect(winProb).toHaveTextContent("Final");
    expect(
      performers.compareDocumentPosition(winProb) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      winProb.compareDocumentPosition(shotChart) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });
});
