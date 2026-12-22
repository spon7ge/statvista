import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { NbaPropPicksTable } from "@/features/nba/league/NbaPropPicksTable";
import { OpenPlayerProvider } from "./openPlayer";
import { PlayerDrawer } from "./PlayerDrawer";

vi.stubGlobal(
  "fetch",
  vi.fn(async () => ({
    ok: true,
    json: async () => ({
      name: "Jayson Tatum",
      team_abbrev: "BOS",
      games: [{ date: "2026-12-16", pts: 31, min: 36, home_away: "away", opp: "NYK" }],
    }),
  })),
);

describe("PlayerDrawer", () => {
  it("opens from a prop board name", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <OpenPlayerProvider>
            <NbaPropPicksTable
              rows={[
                {
                  player_key: null,
                  player_name: "Jayson Tatum",
                  headshot_url: null,
                  team_abbrev: "BOS",
                  opponent_abbrev: "NYK",
                  home_away: "away",
                  stat: "points",
                  market_label: "Over 27.5 Points",
                  side: "over",
                  line: 27.5,
                  game_id: "401810001",
                  game_start_at: null,
                  anchor: {
                    book: "prizepicks",
                    american: -137,
                    url: null,
                    line: 27.5,
                    devig_pct: null,
                    over_american: null,
                    under_american: null,
                  },
                  books: [],
                  fair_pct: null,
                  ip_pct: null,
                  opp_def_rank: null,
                  opp_def_label: null,
                  opp_pace_rank: null,
                  opp_pace_label: null,
                  hit_l5: null,
                  hit_l10: null,
                  hit_l15: null,
                  hit_h2h: null,
                  hits_l10: null,
                  hits_h2h: null,
                  last10: [],
                  season_avg: null,
                  l10_avg: null,
                  l10_span_days: null,
                  l10_missed: null,
                },
              ]}
            />
            <PlayerDrawer />
          </OpenPlayerProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Jayson Tatum" }));
    expect(await screen.findByTestId("player-drawer")).toBeInTheDocument();
    expect(await screen.findByText("2026-12-16")).toBeInTheDocument();
  });
});
