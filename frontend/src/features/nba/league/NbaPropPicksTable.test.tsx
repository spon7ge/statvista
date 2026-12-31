import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
            player_name: "Jayson Tatum",
            headshot_url:
              "https://a.espncdn.com/i/headshots/nba/players/full/4065648.png",
          }),
        ]}
      />,
    );
    const icon = screen.getByTestId("board-row-player-icon");
    const image = icon.querySelector("img");
    expect(image).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nba/players/full/4065648.png",
    );
    fireEvent.error(image!);
    expect(icon).toHaveTextContent("J");
    expect(icon.querySelector("img[src*='headshots']")).not.toBeInTheDocument();
  });

  it("shows the player photo without a circular crop", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            headshot_url:
              "https://a.espncdn.com/i/headshots/nba/players/full/4065648.png",
          }),
        ]}
      />,
    );
    const image = screen
      .getByTestId("board-row-player-icon")
      .querySelector("img[src*='headshots']");
    expect(image).not.toHaveClass("rounded-full");
    expect(image).toHaveClass("object-cover");
  });

  it("uses a larger team logo on the player photo", () => {
    render(<NbaPropPicksTable rows={[fixtureRow()]} />);
    expect(screen.getByTestId("board-row-team-logo")).toHaveClass("size-6");
  });

  it("shows a team logo when the board stamps an ESPN abbrev", () => {
    render(<NbaPropPicksTable rows={[fixtureRow({ team_abbrev: "NO" })]} />);
    expect(screen.getByTestId("board-row-team-logo")).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/teamlogos/nba/500/no.png",
    );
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

  it("shows Hard Rock, Fanatics, BetRivers, and theScore marks in the odds column", () => {
    const { rerender } = render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            books: [
              { book: "hardrock", american: -110, url: null, line: 27.5 },
              { book: "fanatics", american: -105, url: null, line: 27.5 },
            ],
          }),
        ]}
      />,
    );
    let odds = screen.getByTestId("odds-cell");
    expect(odds.querySelector('svg[aria-label="HARDROCK"]')).toBeTruthy();
    expect(
      odds.querySelector('svg[aria-label="HARDROCK"] path'),
    ).toHaveAttribute("fill", "#6A46F3");
    expect(odds.querySelector('svg[aria-label="FANATICS"]')).toBeTruthy();
    expect(
      odds.querySelector('svg[aria-label="FANATICS"] path'),
    ).toHaveAttribute("fill", "#D14A39");
    expect(within(odds).queryByText("HR")).not.toBeInTheDocument();
    expect(within(odds).queryByText("FAN")).not.toBeInTheDocument();

    rerender(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            books: [
              { book: "betrivers", american: -108, url: null, line: 27.5 },
              { book: "thescore", american: -112, url: null, line: 27.5 },
              { book: "fliff", american: -102, url: null, line: 27.5 },
            ],
          }),
        ]}
      />,
    );
    odds = screen.getByTestId("odds-cell");
    expect(odds.querySelector('svg[aria-label="BETRIVERS"]')).toBeTruthy();
    expect(
      odds.querySelector('svg[aria-label="BETRIVERS"] path'),
    ).toHaveAttribute("fill", "#FDB61B");
    expect(odds.querySelector('svg[aria-label="THESCOREBET"]')).toBeTruthy();
    expect(
      odds.querySelector('svg[aria-label="THESCOREBET"] path'),
    ).toHaveAttribute("fill", "#016EFF");
    expect(odds.querySelector('svg[aria-label="Fliff"]')).toBeTruthy();
    expect(odds.querySelector('svg[aria-label="Fliff"] path')).toHaveAttribute(
      "fill",
      "#42E359",
    );
    expect(within(odds).queryByText("BR")).not.toBeInTheDocument();
    expect(within(odds).queryByText("SCR")).not.toBeInTheDocument();
    expect(within(odds).queryByText("FLF")).not.toBeInTheDocument();
  });

  it("shows the Bovada mark in the odds column", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            books: [{ book: "bovada", american: -104, url: null, line: 27.5 }],
          }),
        ]}
      />,
    );
    const odds = screen.getByTestId("odds-cell");
    const bovada = odds.querySelector('svg[aria-label="Bovada"]');
    expect(bovada).toBeTruthy();
    expect(bovada).toHaveAttribute("viewBox", "0 0 56 56");
    expect(bovada?.querySelector("path")).toHaveAttribute("fill", "#CE2029");
    expect(bovada?.querySelector("path")?.getAttribute("d") ?? "").toMatch(
      /^M37\.0968/,
    );
    expect(bovada?.parentElement).toHaveClass("size-3.5");
    expect(within(odds).queryByText("BOV")).not.toBeInTheDocument();
    expect(within(odds).getByText("-104")).toBeInTheDocument();
  });

  it("explains FP, IP, and AVG on hover", async () => {
    const user = userEvent.setup();
    render(<NbaPropPicksTable rows={[fixtureRow()]} />);

    await user.hover(screen.getByRole("button", { name: "FP" }));
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Fair Probability",
    );

    await user.unhover(screen.getByRole("button", { name: "FP" }));
    await user.hover(screen.getByRole("button", { name: "IP" }));
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Implied Probability",
    );

    await user.unhover(screen.getByRole("button", { name: "IP" }));
    await user.hover(screen.getByRole("button", { name: "AVG" }));
    expect(await screen.findByRole("tooltip")).toHaveTextContent(
      "Season average for the prop",
    );
  });

  it("shows L10 as a percentage and the season average after IP", () => {
    render(
      <NbaPropPicksTable
        rows={[
          fixtureRow({
            fair_pct: 61,
            hits_l10: { hits: 7, n: 10 },
            season_avg: 27.4,
            last10: [
              {
                date: "2026-12-01",
                opp: "NYK",
                home_away: "away",
                value: 30,
                min: 34,
                low_min: false,
              },
            ],
          }),
        ]}
      />,
    );

    const headers = screen.getAllByRole("columnheader").map((header) => header.textContent);
    expect(headers.indexOf("FP")).toBe(headers.indexOf("IP") - 1);
    expect(headers.indexOf("AVG")).toBe(headers.indexOf("IP") + 1);
    expect(screen.getByTestId("fp-cell")).toHaveTextContent("61%");
    expect(headers.indexOf("L5")).toBe(headers.indexOf("AVG") + 1);
    const l10 = screen.getByTestId("hit-l10-cell");
    expect(l10).toHaveTextContent("70%");
    expect(l10).not.toHaveTextContent("7/10");
    expect(screen.queryByTestId("form-bars")).not.toBeInTheDocument();
    expect(screen.getByTestId("avg-cell")).toHaveTextContent("27.4");
  });

  it("shows an em dash when the season average is missing", () => {
    render(<NbaPropPicksTable rows={[fixtureRow()]} />);
    expect(screen.getByTestId("avg-cell")).toHaveTextContent("—");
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
