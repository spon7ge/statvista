import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { buildScheduledDetail } from "../lib/testFixtures";
import { NbaPregameCenter } from "./NbaPregameCenter";

vi.mock("@/features/basketball/hooks/useNbaOdds", () => ({
  useNbaOdds: () => ({ data: null, isPending: false }),
}));

vi.mock("@/features/basketball/hooks/useGamePlayers", () => ({
  useGamePlayers: () => ({
    isPending: false,
    isError: false,
    data: {
      espn_event_id: "1",
      as_of_date: "2026-12-17",
      stats_as_of: {
        fetched_at: "2026-12-17T00:00:00Z",
        through_date: "2026-12-16",
        age_hours: 2,
        stale: false,
      },
      warnings: [],
      away: {
        side: "away",
        team: {
          abbrev: "DAL",
          name: "Dallas Mavericks",
          form: { record: "10-5", last_10: "7-3", home: "6-2", away: "4-3" },
          allowed: { pts: 110.2, pts_rank: 8 },
        },
        leaders: [],
        players: [
          {
            player_key: "luka doncic",
            espn_athlete_id: "1",
            name: "Luka Doncic",
            jersey: "77",
            position: "G",
            headshot_url: null,
            injury_status: null,
            season: {
              gp: 10,
              min: 36,
              pts: 32.5,
              reb: 8,
              ast: 9,
              stl: 1,
              blk: 0,
              tov: 3,
              fg_pct: 50,
              fg3m: null,
              fg3_pct: 38,
              ft_pct: 80,
              pra: null,
            },
            l5: null,
            l10: {
              gp: 5,
              min: 36,
              pts: 36,
              reb: 8,
              ast: 9,
              stl: 1,
              blk: 0,
              tov: 3,
              fg_pct: 50,
              fg3m: 4,
              fg3_pct: 40,
              ft_pct: 80,
              pra: 53,
            },
            advanced: { usg_pct: "35.0" },
            last_game: null,
          },
        ],
      },
      home: {
        side: "home",
        team: {
          abbrev: "LAL",
          name: "Los Angeles Lakers",
          form: { record: null, last_10: null, home: null, away: null },
          allowed: { pts: null, pts_rank: null },
        },
        leaders: [],
        players: [],
      },
    },
  }),
}));

function renderWithClient(ui: React.ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NbaPregameCenter", () => {
  it("shows Preview and Players tabs", () => {
    const detail = buildScheduledDetail({ league: "nba" });

    renderWithClient(<NbaPregameCenter detail={detail} />);

    expect(screen.getByTestId("nba-pregame-center")).toBeInTheDocument();
    expect(
      screen.getByTestId("nba-pregame-broadcast-header"),
    ).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Players" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Props" })).toBeInTheDocument();
    expect(
      screen.queryByRole("tab", { name: detail.away.name }),
    ).not.toBeInTheDocument();
  });

  it("opens the players table from the Players tab", async () => {
    const detail = buildScheduledDetail({ league: "nba" });
    const user = userEvent.setup();
    renderWithClient(<NbaPregameCenter detail={detail} />);

    await user.click(screen.getByRole("tab", { name: "Players" }));

    expect(await screen.findByTestId("nba-players-tab")).toBeInTheDocument();
    expect(screen.getByText("Luka Doncic")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "LAL" }));
    expect(screen.queryByText("Luka Doncic")).not.toBeInTheDocument();
  });
});
