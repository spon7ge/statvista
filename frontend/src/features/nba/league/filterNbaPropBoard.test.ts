import { describe, expect, it } from "vitest";
import {
  collectNbaBoardPropositionOptions,
  filterNbaPropBoardRows,
} from "./filterNbaPropBoard";
import type { ApiPropBoardRow } from "@/shared/lib/api";

const row = (over: Partial<ApiPropBoardRow>): ApiPropBoardRow =>
  ({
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
    game_start_at: null,
    anchor: { book: "prizepicks", american: -137, url: null, line: 27.5 },
    books: [{ book: "draftkings", american: -110, url: null, line: 27.5 }],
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
    ...over,
  }) as ApiPropBoardRow;

describe("filterNbaPropBoardRows", () => {
  it("keeps rows whose book count is one of the selected counts", () => {
    const rows = [
      row({ player_name: "Jayson Tatum" }),
      row({ player_name: "Jaylen Brown", books: [] }),
    ];
    expect(
      filterNbaPropBoardRows(rows, {
        query: "",
        bookCounts: new Set(["1"]),
      }).map((r) => r.player_name),
    ).toEqual(["Jaylen Brown"]);
  });

  it("keeps tennis win and cover rows when those sides are selected", () => {
    const rows = [
      row({ player_name: "Iga Swiatek", side: "win" }),
      row({ player_name: "Aryna Sabalenka", side: "cover" }),
      row({ player_name: "Coco Gauff", side: "over" }),
    ];
    expect(
      filterNbaPropBoardRows(rows, {
        query: "",
        sides: new Set(["win", "cover"]),
      }).map((r) => r.player_name),
    ).toEqual(["Iga Swiatek", "Aryna Sabalenka"]);
  });
});

describe("collectNbaBoardPropositionOptions", () => {
  it("strips NBA over/under prefixes from market labels", () => {
    expect(collectNbaBoardPropositionOptions([row({})])).toEqual([
      { value: "points", label: "Points" },
    ]);
  });

  it("labels tennis markets from the spec, not the first handicap", () => {
    const rows = [
      row({
        player_name: "Iga Swiatek",
        stat: "games_spread",
        market_label: "Games -3.5",
        side: "cover",
        line: -3.5,
      }),
      row({
        player_name: "Iga Swiatek",
        stat: "moneyline",
        market_label: "Moneyline",
        side: "win",
        line: null,
      }),
      row({
        player_name: "Iga Swiatek",
        stat: "total_games",
        market_label: "Over 22.5 Total Games",
        side: "over",
        line: 22.5,
      }),
      row({
        player_name: "Iga Swiatek",
        stat: "games_won",
        market_label: "Over 12.5 Games Won",
        side: "over",
        line: 12.5,
      }),
    ];
    expect(collectNbaBoardPropositionOptions(rows)).toEqual([
      { value: "games_spread", label: "Games Spread" },
      { value: "games_won", label: "Games Won" },
      { value: "moneyline", label: "Moneyline" },
      { value: "total_games", label: "Total Games" },
    ]);
  });
});
