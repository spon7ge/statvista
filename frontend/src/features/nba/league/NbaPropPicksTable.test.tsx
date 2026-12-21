import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ApiPropBoardRow } from "@/shared/lib/api";
import { NbaPropPicksTable } from "./NbaPropPicksTable";

function fixtureRow(
  over: Partial<ApiPropBoardRow> = {},
): ApiPropBoardRow {
  return {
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
    books: [{ book: "draftkings", american: -110, url: null, line: 27.5 }],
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
    ...over,
  };
}

describe("NbaPropPicksTable", () => {
  it("stacks the PrizePicks mark under the line number", () => {
    render(<NbaPropPicksTable rows={[fixtureRow()]} />);
    const lineCell = screen.getByTestId("line-cell");
    expect(lineCell).toHaveTextContent("27.5");
    expect(lineCell).toHaveTextContent("-137");
    const prizePicks = lineCell.querySelector('svg[aria-label="PRIZEPICKS"]');
    expect(prizePicks).toBeTruthy();
    expect(prizePicks).toHaveAttribute("width", "20");
    expect(prizePicks?.querySelector("path")).toHaveAttribute("fill", "#7514F5");
    expect(prizePicks?.parentElement).toHaveClass("size-3.5");
    const odds = screen.getByTestId("odds-cell");
    expect(within(odds).getByText("-110")).toBeInTheDocument();
    expect(within(odds).queryByText("27.5")).not.toBeInTheDocument();
  });

  it("stacks the anchor book mark and em dash when American is missing", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            anchor: {
              book: "draftkings",
              american: null,
              url: null,
              line: 27.5,
              devig_pct: null,
              over_american: null,
              under_american: null,
            },
          }),
        ]}
      />,
    );
    const lineCell = screen.getByTestId("line-cell");
    expect(lineCell).toHaveTextContent("27.5");
    expect(lineCell).toHaveTextContent("—");
    const draftKings = lineCell.querySelector('svg[aria-label="DraftKings"]');
    expect(draftKings).toBeTruthy();
    expect(draftKings?.querySelector("path")).toHaveAttribute("fill", "#75B338");
    expect(draftKings?.parentElement).toHaveClass("size-3.5");
    expect(lineCell).not.toHaveTextContent("-137");
  });

  it("shows the headshot and falls back to an initial when it fails", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            player_name: "Jannik Sinner",
            headshot_url:
              "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png",
          }),
        ]}
      />,
    );
    const icon = screen.getByTestId("board-row-player-icon");
    const image = icon.querySelector("img");
    expect(image).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/tennis/players/full/3623.png",
    );
    fireEvent.error(image!);
    expect(icon).toHaveTextContent("J");
    expect(icon.querySelector("img[src*='headshots']")).not.toBeInTheDocument();
  });

  it("does not show a matchup next to the player name", () => {
    render(<NbaPropPicksTable rows={[fixtureRow()]} />);
    expect(screen.getByTestId("board-row-name")).toHaveTextContent(
      "Jayson Tatum",
    );
    expect(screen.getByTestId("board-row-market")).toHaveTextContent(
      "Over 27.5 Points",
    );
    expect(screen.queryByTestId("board-row-matchup")).not.toBeInTheDocument();
    expect(screen.queryByText("BOS @ NYK")).not.toBeInTheDocument();
  });

  it("uses the game team-odds Pinnacle logo instead of PIN", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            books: [{ book: "pinnacle", american: -105, url: null, line: 27.5 }],
          }),
        ]}
      />,
    );
    const odds = screen.getByTestId("odds-cell");
    const pinnacle = odds.querySelector('svg[aria-label="Pinnacle"]');
    expect(pinnacle).toBeTruthy();
    expect(pinnacle?.querySelector("path")).toHaveAttribute("fill", "#E84C00");
    expect(pinnacle?.parentElement).toHaveClass("size-3.5");
    expect(within(odds).queryByText("PIN")).not.toBeInTheDocument();
    expect(within(odds).getByText("-105")).toBeInTheDocument();
  });

  it("shows the Polymarket mark in the odds column", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            books: [
              { book: "polymarket", american: -110, url: null, line: 27.5 },
              { book: "fanduel", american: -108, url: null, line: 27.5 },
              { book: "underdog", american: -105, url: null, line: 27.5 },
            ],
          }),
        ]}
      />,
    );
    const odds = screen.getByTestId("odds-cell");
    const polymarket = odds.querySelector('svg[aria-label="POLYMARKET"]');
    expect(polymarket?.querySelector("path")?.getAttribute("d")).toContain(
      "M44.4352 45.5117",
    );
    expect(polymarket?.querySelector("path")).toHaveAttribute("fill", "#1493FF");
    expect(odds.querySelector('svg[aria-label="FanDuel"] path')).toHaveAttribute(
      "fill",
      "#1493FF",
    );
    expect(polymarket?.parentElement).toHaveClass("size-3.5");
    expect(within(odds).queryByText("POL")).not.toBeInTheDocument();
    expect(within(odds).getByText("-110")).toBeInTheDocument();
  });

  it("shows the Kalshi mark in the odds column", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            books: [
              { book: "kalshi", american: -110, url: null, line: 27.5 },
              { book: "fanduel", american: -108, url: null, line: 27.5 },
              { book: "underdog", american: -105, url: null, line: 27.5 },
            ],
          }),
        ]}
      />,
    );
    const odds = screen.getByTestId("odds-cell");
    const kalshi = odds.querySelector('svg[aria-label="KALSHI"]');
    expect(kalshi?.querySelector("path")).toHaveAttribute("fill", "#5FCF9A");
    expect(kalshi?.parentElement).toHaveClass("size-3.5");
    expect(odds.querySelector('svg[aria-label="FanDuel"] path')).toHaveAttribute(
      "fill",
      "#1493FF",
    );
    expect(
      odds.querySelector('svg[aria-label="UNDERDOG"] path'),
    ).toHaveAttribute("fill", "#FEFC00");
    expect(within(odds).queryByText("KAL")).not.toBeInTheDocument();
    expect(within(odds).getByText("-110")).toBeInTheDocument();
  });

  it("shows ML in the line cell when the line is null", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            player_name: "Iga Swiatek",
            stat: "moneyline",
            market_label: "Moneyline",
            side: "win",
            line: null,
            last10: [
              {
                date: "2026-12-01",
                opp: null,
                home_away: null,
                value: 1,
                min: null,
                low_min: false,
              },
              {
                date: "2026-11-28",
                opp: null,
                home_away: null,
                value: 0,
                min: null,
                low_min: false,
              },
            ],
          }),
        ]}
      />,
    );
    const lineCell = screen.getByTestId("line-cell");
    expect(lineCell).toHaveTextContent("ML");
    expect(lineCell).not.toHaveTextContent("null");
    const bars = screen.getByTestId("form-bars");
    const hits = [...bars.querySelectorAll("rect")].map((bar) =>
      bar.getAttribute("data-hit"),
    );
    expect(hits).toEqual(["no", "yes"]);
  });

  it("shows the handicap and scores cover form bars with handicap-adjusted cover", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            player_name: "Iga Swiatek",
            stat: "games_spread",
            market_label: "Games -3.5",
            side: "cover",
            line: -3.5,
            last10: [
              {
                date: "2026-12-01",
                opp: null,
                home_away: null,
                value: 4,
                min: null,
                low_min: false,
              },
              {
                date: "2026-11-28",
                opp: null,
                home_away: null,
                value: 2,
                min: null,
                low_min: false,
              },
            ],
          }),
        ]}
      />,
    );
    expect(screen.getByTestId("line-cell")).toHaveTextContent("-3.5");
    const bars = screen.getByTestId("form-bars");
    const hits = [...bars.querySelectorAll("rect")].map((bar) =>
      bar.getAttribute("data-hit"),
    );
    // FormBars reverses last10. A -3.5 favorite who wins by 2 misses the cover.
    expect(hits).toEqual(["no", "yes"]);
  });

  it("scores a +3.5 cover form bar as a hit when the player loses by 2", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            player_name: "Iga Swiatek",
            stat: "games_spread",
            market_label: "Games +3.5",
            side: "cover",
            line: 3.5,
            last10: [
              {
                date: "2026-12-01",
                opp: null,
                home_away: null,
                value: -2,
                min: null,
                low_min: false,
              },
            ],
          }),
        ]}
      />,
    );
    expect(screen.getByTestId("line-cell")).toHaveTextContent("3.5");
    const bars = screen.getByTestId("form-bars");
    const hits = [...bars.querySelectorAll("rect")].map((bar) =>
      bar.getAttribute("data-hit"),
    );
    expect(hits).toEqual(["yes"]);
  });

  it("paints a non-negative cover form bar for a negative game margin", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            player_name: "Iga Swiatek",
            stat: "games_spread",
            market_label: "Games +3.5",
            side: "cover",
            line: 3.5,
            last10: [
              {
                date: "2026-12-01",
                opp: null,
                home_away: null,
                value: 4,
                min: null,
                low_min: false,
              },
              {
                date: "2026-11-28",
                opp: null,
                home_away: null,
                value: -2,
                min: null,
                low_min: false,
              },
            ],
          }),
        ]}
      />,
    );
    const bars = [...screen.getByTestId("form-bars").querySelectorAll("rect")];
    const heights = bars.map((bar) => Number(bar.getAttribute("height")));
    expect(heights.every((height) => Number.isFinite(height) && height >= 0)).toBe(
      true,
    );
    // FormBars reverses last10, so the first rect is the -2 margin.
    expect(heights[0]).toBeGreaterThan(0);
  });

  it("draws divider lines between L5, L10, L15, and H2H", () => {
    render(<NbaPropPicksTable rows={[fixtureRow()]} />);
    for (const testId of [
      "hit-l5-cell",
      "hit-l10-cell",
      "hit-l15-cell",
      "hit-h2h-cell",
    ]) {
      expect(screen.getByTestId(testId).className).toContain("border-l");
      expect(screen.getByTestId(testId).className).toContain("border-line");
    }
  });

  it("uses the team logo resolver it is given", () => {
    render(
      <NbaPropPicksTable
        rows={[fixtureRow({ team_abbrev: "MIN" })]}
        teamLogoUrl={() => "https://a.espncdn.com/i/teamlogos/nfl/500/min.png"}
      />,
    );
    expect(screen.getByTestId("board-row-team-logo")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nfl/500/min.png",
    );
  });
});
