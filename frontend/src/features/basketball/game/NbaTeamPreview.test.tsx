import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import type { ApiNbaTeamPreviewResponse } from "@/shared/lib/api";
import { NbaTeamPreview } from "./NbaTeamPreview";

const fixture: ApiNbaTeamPreviewResponse = {
  side: "away",
  team: { id: "9", abbrev: "GS", name: "Golden State Warriors", logo_url: null },
  leaders: [],
  roster: [
    {
      player_id: "1",
      name: "S. Curry",
      jersey: "30",
      position: "G",
      gp: 4,
      gs: 4,
      min: "32.0",
      pts: "28.5",
      reb: "4.0",
      ast: "6.1",
      stl: "1.0",
      blk: "0.2",
      to: "2.4",
      fgm: "10.1",
      fga: "21.5",
      fg_pct: ".470",
      fg3m: "4.2",
      fg3a: "10.2",
      fg3_pct: ".410",
      ftm: "4.1",
      fta: "4.5",
      ft_pct: ".920",
      oreb: "0.6",
      dreb: "3.4",
      pf: "1.8",
      usg_pct: "31.2",
      efg_pct: "58.4",
      ts_pct: "62.0",
      ast_pct: "28.0",
      ast_to: "2.5",
      oreb_pct: "1.1",
      dreb_pct: "8.4",
      reb_pct: "5.0",
      tov_pct: "12.0",
      off_rtg: "120.0",
      def_rtg: "108.0",
      net_rtg: "12.0",
      pie: "18.5",
      plus_minus: null,
      headshot_url: null,
    },
  ],
};

const SEASON_AVG_COLUMNS = [
  "Name",
  "GP",
  "GS",
  "MIN",
  "PTS",
  "REB",
  "AST",
  "STL",
  "BLK",
  "FGM",
  "FGA",
  "FG%",
  "3PM",
  "3PA",
  "3P%",
  "FTM",
  "FTA",
  "FT%",
  "TS%",
  "OREB",
  "DREB",
  "TOV",
  "PF",
] as const;

describe("NbaTeamPreview", () => {
  it("shows season averages in the requested column order", () => {
    render(<NbaTeamPreview data={fixture} isPending={false} error={null} />);

    const table = screen.getByTestId("nba-team-roster-table");
    const text = table.textContent ?? "";
    let cursor = 0;
    for (const column of SEASON_AVG_COLUMNS) {
      const next = text.indexOf(column, cursor);
      expect(next).toBeGreaterThanOrEqual(cursor);
      cursor = next + column.length;
    }
    expect(screen.queryByText("USG%")).not.toBeInTheDocument();
    expect(screen.queryByText("PIE")).not.toBeInTheDocument();
    expect(screen.queryByText("+/-")).not.toBeInTheDocument();
    expect(text).toContain("62.0");
  });

  it("keeps a long last name on one line", () => {
    render(
      <NbaTeamPreview
        data={{
          ...fixture,
          leaders: [
            {
              key: "bpg",
              label: "BPG",
              rank: 10,
              value: "1.4",
              player_id: "6",
              last_name: "Murray-Boyles",
              name: "Collin Murray-Boyles",
              headshot_url: null,
            },
          ],
        }}
        isPending={false}
        error={null}
      />,
    );

    const card = screen.getByTestId("nba-team-leader-card-bpg");
    const name = within(card).getByText("Murray-Boyles");
    expect(card).toHaveClass("min-w-0");
    expect(name).toHaveClass("truncate", "w-full");
    expect(name).toHaveAttribute("title", "Murray-Boyles");
    expect(card.parentElement).toHaveClass(
      "grid-cols-2",
      "@[648px]/game:grid-cols-5",
    );
  });

  it("shows the profile headshot without a circular crop", () => {
    render(
      <NbaTeamPreview
        data={{
          ...fixture,
          leaders: [
            {
              key: "ppg",
              label: "PPG",
              rank: 5,
              value: "28.9",
              player_id: "3975",
              last_name: "Curry",
              name: "Stephen Curry",
              headshot_url:
                "https://a.espncdn.com/i/headshots/nba/players/full/3975.png",
            },
          ],
        }}
        isPending={false}
        error={null}
      />,
    );

    const headshot = screen.getByTestId("nba-team-leader-headshot-ppg");
    expect(headshot).toHaveAttribute(
      "src",
      "https://a.espncdn.com/i/headshots/nba/players/full/3975.png",
    );
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(
      <NbaTeamPreview
        data={{
          ...fixture,
          leaders: [
            {
              key: "ppg",
              label: "PPG",
              rank: 5,
              value: "28.9",
              player_id: "3975",
              last_name: "Curry",
              name: "Stephen Curry",
              headshot_url:
                "https://a.espncdn.com/i/headshots/nba/players/full/3975.png",
            },
          ],
        }}
        isPending={false}
        error={null}
      />,
    );

    const card = screen.getByTestId("nba-team-leader-card-ppg");
    const photo = screen.getByTestId("nba-team-leader-photo-ppg");
    const headshot = screen.getByTestId("nba-team-leader-headshot-ppg");

    expect(card).toHaveClass("grid-rows-2", "rounded-[16px]", "border", "border-line");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });
});
