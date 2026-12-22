import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ApiNbaPropBoardRow } from "@/shared/lib/api";
import { FormBars } from "./FormBars";
import { HitCountCell } from "./HitCountCell";
import { keyPropRows } from "./KeyPropsCard";

function row(over: Partial<ApiNbaPropBoardRow>): ApiNbaPropBoardRow {
  return {
    player_key: "a",
    player_name: "A",
    headshot_url: null,
    team_abbrev: "DAL",
    opponent_abbrev: "LAL",
    home_away: "home",
    stat: "points",
    market_label: "Over 20.5 Points",
    side: "over",
    line: 20.5,
    game_id: "401810001",
    game_start_at: null,
    anchor: {
      book: "prizepicks",
      american: -137,
      url: null,
      line: 20.5,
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
    hits_l10: { hits: 7, n: 10 },
    hits_h2h: null,
    last10: [],
    season_avg: null,
    l10_avg: null,
    l10_span_days: null,
    l10_missed: null,
    ...over,
  };
}

describe("prop form display", () => {
  it("paints a hit with the hit color and a miss at 35 percent", () => {
    const { container } = render(
      <FormBars
        line={20}
        games={[
          { value: 30, low_min: false },
          { value: 10, low_min: false },
        ]}
      />,
    );
    const bars = container.querySelectorAll("rect");
    expect(bars[0]?.getAttribute("data-hit")).toBe("no");
    expect(bars[0]?.getAttribute("fill")).toContain("35%");
    expect(bars[1]?.getAttribute("data-hit")).toBe("yes");
    expect(bars[1]?.getAttribute("fill")).toBe("var(--c4)");
  });

  it("paints an under's hits, so seven unders are gold and three overs are not", () => {
    const games = [
      ...Array.from({ length: 3 }, () => ({ value: 30, low_min: false })),
      ...Array.from({ length: 7 }, () => ({ value: 10, low_min: false })),
    ];
    const { container } = render(<FormBars line={20} side="under" games={games} />);
    const gold = [...container.querySelectorAll("rect")].filter(
      (bar) => bar.getAttribute("fill") === "var(--c4)",
    );
    expect(gold).toHaveLength(7);
  });

  it("shows an em dash when the sample is under three games", () => {
    render(<HitCountCell count={{ hits: 1, n: 2 }} />);
    expect(screen.getByText("—")).toBeInTheDocument();
  });

  it("orders key props by L10 hit rate, then by book count", () => {
    const picked = keyPropRows([
      row({ player_name: "Low", hits_l10: { hits: 5, n: 10 }, books: [{ book: "a" } as never] }),
      row({
        player_name: "Tied",
        hits_l10: { hits: 8, n: 10 },
        books: [{ book: "a" } as never],
      }),
      row({
        player_name: "More books",
        player_key: "b",
        hits_l10: { hits: 8, n: 10 },
        books: [{ book: "a" } as never, { book: "b" } as never],
      }),
      row({ player_name: "Short", hits_l10: { hits: 4, n: 4 } }),
    ]);
    expect(picked.map((item) => item.player_name)).toEqual([
      "More books",
      "Tied",
      "Low",
    ]);
  });
});
