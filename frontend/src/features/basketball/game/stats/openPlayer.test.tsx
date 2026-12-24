import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { NbaPropPicksTable } from "@/features/nba/league/NbaPropPicksTable";
import { BoxScore } from "../BoxScore";
import { buildGameDetailFixture } from "../../lib/testFixtures";
import { OpenPlayerProvider, PlayerNameButton, PlayerNameText } from "./openPlayer";

describe("NBA player links", () => {
  it("links NBA names to the profile slug", () => {
    render(
      <MemoryRouter>
        <OpenPlayerProvider>
          <PlayerNameButton name="Shai Gilgeous-Alexander" />
          <PlayerNameText name="Flagg" fullName="Cooper Flagg" />
        </OpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("link", { name: "Shai Gilgeous-Alexander" }),
    ).toHaveAttribute("href", "/nba/players/shai-gilgeous-alexander");
    expect(screen.getByRole("link", { name: "Flagg" })).toHaveAttribute(
      "href",
      "/nba/players/cooper-flagg",
    );
  });

  it("leaves names unlinked without the NBA provider", () => {
    render(
      <MemoryRouter>
        <PlayerNameButton name="Kayla Thornton" />
        <PlayerNameText name="Wilson" fullName="A'ja Wilson" />
        <BoxScore
          detail={buildGameDetailFixture({
            league: "wnba",
            boxScore: {
              columns: ["PTS"],
              away: [
                {
                  name: "Kayla Thornton",
                  didNotPlay: false,
                  values: ["6"],
                  espnAthleteId: null,
                  starter: true,
                  dnpReason: null,
                  playerKey: "kayla thornton",
                },
              ],
              home: [],
            },
          })}
        />
        <NbaPropPicksTable
          rows={[
            {
              player_name: "Jayson Tatum",
              headshot_url: null,
              team_abbrev: "BOS",
              opponent_abbrev: "NYK",
              home_away: "away",
              stat: "points",
              market_label: "Over 27.5 Points",
              side: "over",
              line: 27.5,
              game_id: "1",
              game_start_at: "2026-10-23T23:30:00Z",
              anchor: {
                book: "prizepicks",
                american: -137,
                url: null,
                line: 27.5,
                devig_pct: null,
                over_american: -137,
                under_american: -137,
              },
              books: [],
              fair_pct: null,
              ip_pct: 55,
              opp_def_rank: null,
              opp_def_label: null,
              opp_pace_rank: null,
              opp_pace_label: null,
              hit_l5: 80,
              hit_l10: 70,
              hit_l15: 60,
              hit_h2h: 50,
              player_key: null,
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
      </MemoryRouter>,
    );
    expect(screen.queryByRole("link", { name: "Kayla Thornton" })).toBeNull();
    expect(screen.getAllByRole("button", { name: "Kayla Thornton" }).length).toBeGreaterThan(0);
    expect(screen.getByText("Wilson")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Wilson" })).toBeNull();
    expect(screen.getByRole("button", { name: "Jayson Tatum" })).toBeInTheDocument();
  });
});
