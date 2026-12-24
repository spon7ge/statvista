import { describe, expect, it } from "vitest";
import type { ApiPropBoardRow } from "@/shared/lib/api";
import {
  BOOK_CHIP_ORDER,
  NBA_BOOK_CHIP_ORDER,
  compareNbaPropBoardDefault,
  sortNbaPropBoardRows,
} from "./sortNbaPropBoard";

function row(over: Partial<ApiPropBoardRow>): ApiPropBoardRow {
  return {
    player_name: "Iga Swiatek",
    headshot_url: null,
    opponent_abbrev: "Aryna Sabalenka",
    stat: "moneyline",
    market_label: "Moneyline",
    side: "win",
    line: null,
    game_start_at: "2026-10-23T23:30:00Z",
    anchor: {
      book: "draftkings",
      american: -150,
      url: null,
      line: null,
      devig_pct: null,
      over_american: null,
      under_american: null,
    },
    books: [],
    fair_pct: null,
    ip_pct: 55,
    hit_l5: 80,
    hit_l10: 70,
    hit_l15: 60,
    hit_h2h: 50,
    player_key: null,
    hits_l10: null,
    hits_h2h: null,
    last10: [],
    ...over,
  } as ApiPropBoardRow;
}

describe("BOOK_CHIP_ORDER", () => {
  it("includes Polymarket so NFL and tennis props can select that book", () => {
    expect(BOOK_CHIP_ORDER).toContain("polymarket");
    expect(BOOK_CHIP_ORDER.indexOf("polymarket")).toBeGreaterThan(
      BOOK_CHIP_ORDER.indexOf("kalshi"),
    );
  });

  it("keeps tennis on the scraped books and adds the PropLine sportsbooks for NBA", () => {
    expect(BOOK_CHIP_ORDER).not.toContain("betmgm");
    expect(NBA_BOOK_CHIP_ORDER).toEqual([
      "prophetx",
      "novig",
      "pinnacle",
      "draftkings",
      "fanduel",
      "kalshi",
      "polymarket",
      "bovada",
      "hardrock",
      "fanatics",
      "betmgm",
      "betrivers",
      "thescore",
      "fliff",
      "prizepicks",
      "underdog",
    ]);
    expect(NBA_BOOK_CHIP_ORDER).not.toContain("caesars");
  });
});

describe("compareNbaPropBoardDefault", () => {
  it("orders tennis sides win, cover, over, under and stays antisymmetric", () => {
    const win = row({ side: "win", stat: "moneyline", line: null });
    const cover = row({
      side: "cover",
      stat: "moneyline",
      market_label: "Games -3.5",
      line: -3.5,
    });

    expect(compareNbaPropBoardDefault(win, cover)).toBeLessThan(0);
    expect(compareNbaPropBoardDefault(cover, win)).toBeGreaterThan(0);
    expect(
      compareNbaPropBoardDefault(win, cover) +
        compareNbaPropBoardDefault(cover, win),
    ).toBe(0);
  });

  it("keeps NBA over rows ahead of under rows", () => {
    const over = row({
      player_name: "Jayson Tatum",
      stat: "points",
      market_label: "Over 27.5 Points",
      side: "over",
      line: 27.5,
    });
    const under = row({
      player_name: "Jayson Tatum",
      stat: "points",
      market_label: "Under 27.5 Points",
      side: "under",
      line: 27.5,
    });

    expect(compareNbaPropBoardDefault(over, under)).toBeLessThan(0);
    expect(compareNbaPropBoardDefault(under, over)).toBeGreaterThan(0);
  });
});

describe("sortNbaPropBoardRows", () => {
  it("sorts by season average and parks a missing average last", () => {
    const high = row({ player_name: "Zed", season_avg: 30.2 });
    const low = row({ player_name: "Ann", season_avg: 12.5 });
    const missing = row({ player_name: "Mia", season_avg: null });

    expect(
      sortNbaPropBoardRows([low, missing, high], {
        key: "avg",
        direction: "desc",
      }).map((item) => item.player_name),
    ).toEqual(["Zed", "Ann", "Mia"]);
  });

  it("sorts mixed tennis sides without depending on input order", () => {
    const cover = row({
      side: "cover",
      stat: "moneyline",
      market_label: "Games -3.5",
      line: -3.5,
    });
    const win = row({ side: "win", stat: "moneyline", line: null });

    expect(
      sortNbaPropBoardRows([cover, win], null).map((item) => item.side),
    ).toEqual(["win", "cover"]);
    expect(
      sortNbaPropBoardRows([win, cover], null).map((item) => item.side),
    ).toEqual(["win", "cover"]);
  });
});
