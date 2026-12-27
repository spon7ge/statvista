import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { ApiNflTeamPreviewResponse } from "@/shared/lib/api";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { NflTeamPreview } from "./NflTeamPreview";

type RosterRow = ApiNflTeamPreviewResponse["roster"][number];

function rosterRow(
  overrides: Partial<RosterRow> & Pick<RosterRow, "player_id" | "name">,
): RosterRow {
  return {
    jersey: null,
    position: null,
    gp: null,
    pass_cmp: null,
    pass_att: null,
    pass_pct: null,
    pass_att_g: null,
    pass_yds: null,
    pass_avg: null,
    pass_yds_g: null,
    pass_td: null,
    ints: null,
    pass_rtg: null,
    pass_td_pct: null,
    pass_int_pct: null,
    pass_lng: null,
    pass_sck: null,
    pass_sck_yds: null,
    rush_att: null,
    rush_att_g: null,
    rush_yds: null,
    rush_ypc: null,
    rush_yds_g: null,
    rush_td: null,
    rush_lng: null,
    rec: null,
    rec_tgt: null,
    rec_g: null,
    rec_yds: null,
    rec_avg: null,
    rec_yds_g: null,
    rec_td: null,
    rec_lng: null,
    scrim_plays: null,
    scrim_yds: null,
    tackles: null,
    sacks: null,
    def_tkl: null,
    def_ast: null,
    def_comb: null,
    def_tfl: null,
    def_pdef: null,
    def_int: null,
    def_int_yds: null,
    def_int_avg: null,
    def_td: null,
    def_int_lng: null,
    headshot_url: null,
    ...overrides,
  };
}

const fixture: ApiNflTeamPreviewResponse = {
  side: "away",
  team: { id: "34", abbrev: "HOU", name: "Houston Texans", logo_url: null },
  leaders: [],
  roster: [
    rosterRow({
      player_id: "4432577",
      name: "C.J. Stroud",
      jersey: "7",
      position: "QB",
      gp: 13,
      pass_cmp: "305",
      pass_att: "478",
      pass_pct: "63.8",
      pass_att_g: "36.8",
      pass_yds: "3494",
      pass_avg: "7.3",
      pass_yds_g: "268.8",
      pass_td: "26",
      ints: "6",
      pass_rtg: "98.6",
      pass_td_pct: "5.4",
      pass_int_pct: "1.3",
      pass_lng: "63",
      pass_sck: "28",
      pass_sck_yds: "175",
      rush_att: "38",
      rush_att_g: "2.9",
      rush_yds: "188",
      rush_ypc: "4.9",
      rush_yds_g: "14.5",
      rush_td: "1",
      rush_lng: "18",
      rec: "0",
      rec_yds: "0",
      rec_td: "0",
      scrim_plays: "38",
      scrim_yds: "188",
      tackles: "0",
      sacks: "0",
    }),
    rosterRow({
      player_id: "qb-backup",
      name: "Davis Mills",
      jersey: "10",
      position: "QB",
      gp: 1,
      pass_yds: "0",
      pass_td: "0",
      ints: "0",
      rush_yds: "0",
      rec: "0",
      rec_yds: "0",
    }),
    rosterRow({
      player_id: "punter",
      name: "Kai Kroeger",
      jersey: "38",
      position: "P",
      gp: 13,
      pass_yds: "10",
    }),
    rosterRow({
      player_id: "2",
      name: "Woody Marks",
      // Live ESPN shortName is "W. Marks"; the table must slug this full name.
      jersey: "27",
      position: "RB",
      gp: 12,
      rush_att: "137",
      rush_att_g: "11.4",
      rush_yds: "489",
      rush_ypc: "3.6",
      rush_yds_g: "40.8",
      rush_td: "2",
      rush_lng: "14",
      rec: "25",
      rec_tgt: "32",
      rec_g: "2.1",
      rec_yds: "177",
      rec_avg: "7.1",
      rec_yds_g: "14.8",
      rec_td: "0",
      rec_lng: "22",
      scrim_plays: "162",
      scrim_yds: "666",
    }),
    rosterRow({
      player_id: "3",
      name: "Nico Collins",
      jersey: "12",
      position: "WR",
      gp: 11,
      rush_att: "2",
      rush_yds: "12",
      rush_td: "0",
      rec: "56",
      rec_tgt: "86",
      rec_g: "5.1",
      rec_yds: "736",
      rec_avg: "13.1",
      rec_yds_g: "66.9",
      rec_td: "6",
      rec_lng: "45",
      scrim_plays: "58",
      scrim_yds: "748",
    }),
    rosterRow({
      player_id: "de",
      name: "Will Anderson Jr.",
      jersey: "51",
      position: "DE",
      gp: 12,
      tackles: "46",
      sacks: "11.5",
      def_tkl: "24",
      def_ast: "22",
      def_comb: "46",
      def_tfl: "16",
      def_pdef: "1",
      def_int: "1",
      def_int_yds: "35",
      def_int_avg: "35.0",
      def_td: "1",
      def_int_lng: "35",
    }),
    rosterRow({
      player_id: "ol",
      name: "Laremy Tunsil",
      jersey: "78",
      position: "OT",
      gp: 14,
    }),
  ],
};

describe("NflTeamPreview", () => {
  it("splits season stats into passing, rushing, receiving, and defense boxes", () => {
    render(<NflTeamPreview data={fixture} isPending={false} error={null} />);

    const passing = screen.getByTestId("nfl-team-passing-table");
    const rushing = screen.getByTestId("nfl-team-rushing-table");
    const receiving = screen.getByTestId("nfl-team-receiving-table");
    const defense = screen.getByTestId("nfl-team-defense-table");

    expect(screen.getByRole("heading", { name: "Passing" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Rushing" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Receiving" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Defense" })).toBeInTheDocument();

    expect(passing.textContent).toContain("C.J. Stroud");
    expect(passing.textContent).toContain("Davis Mills");
    expect(passing.textContent).toContain("3494");
    expect(passing.textContent).not.toContain("Kai Kroeger");
    expect(passing.textContent).not.toContain("Woody Marks");

    expect(rushing.textContent).toContain("Woody Marks");
    expect(rushing.textContent).toContain("C.J. Stroud");
    expect(rushing.textContent).toContain("Nico Collins");
    expect(rushing.textContent).not.toContain("Davis Mills");
    expect(rushing.textContent).toContain("489");

    expect(receiving.textContent).toContain("Nico Collins");
    expect(receiving.textContent).toContain("Woody Marks");
    expect(receiving.textContent).toContain("736");
    expect(receiving.textContent).not.toContain("C.J. Stroud");

    expect(defense.textContent).toContain("Will Anderson Jr.");
    expect(defense.textContent).toContain("11.5");
    expect(defense.textContent).not.toContain("Laremy Tunsil");
    expect(defense.textContent).not.toContain("C.J. Stroud");

    const preview = screen.getByTestId("nfl-team-preview");
    const headings = [...preview.querySelectorAll("h2")].map(
      (heading) => heading.textContent,
    );
    expect(headings).toEqual([
      "Passing",
      "Rushing",
      "Receiving",
      "Defense",
    ]);
  });

  it("shows the full passing, rushing, and receiving column sets", () => {
    render(<NflTeamPreview data={fixture} isPending={false} error={null} />);

    const passing = screen.getByTestId("nfl-team-passing-table");
    const rushing = screen.getByTestId("nfl-team-rushing-table");
    const receiving = screen.getByTestId("nfl-team-receiving-table");

    expect(
      [...passing.querySelectorAll("span.uppercase")].map((cell) => cell.textContent),
    ).toEqual([
      "GP",
      "CMP",
      "ATT",
      "PCT",
      "ATT/G",
      "YDS",
      "AVG",
      "YDS/G",
      "TD",
      "INT",
      "RTG",
      "TD%",
      "INT%",
      "LNG",
      "SCK",
      "SCKY",
    ]);
    expect(
      [...rushing.querySelectorAll("span.uppercase")].map((cell) => cell.textContent),
    ).toEqual([
      "GP",
      "ATT",
      "ATT/G",
      "YDS",
      "YPC",
      "YDS/G",
      "TD",
      "LNG",
      "PLY SCM",
      "YDS SCM",
    ]);
    expect(
      [...receiving.querySelectorAll("span.uppercase")].map((cell) => cell.textContent),
    ).toEqual([
      "GP",
      "REC",
      "TRG",
      "REC/G",
      "YDS",
      "AVG",
      "YDS/G",
      "TD",
      "LNG",
      "PLY SCM",
      "YDS SCM",
    ]);

    expect(passing.textContent).toContain("305");
    expect(passing.textContent).toContain("63.8");
    expect(passing.textContent).toContain("98.6");
    expect(rushing.textContent).toContain("137");
    expect(rushing.textContent).toContain("3.6");
    expect(receiving.textContent).toContain("86");
    expect(receiving.textContent).toContain("13.1");
  });

  it("shows the full defense column set", () => {
    render(<NflTeamPreview data={fixture} isPending={false} error={null} />);

    const defense = screen.getByTestId("nfl-team-defense-table");
    expect(
      [...defense.querySelectorAll("span.uppercase")].map((cell) => cell.textContent),
    ).toEqual([
      "GP",
      "TKL",
      "AST",
      "COMB",
      "TFL",
      "SCK",
      "PDEF",
      "INT",
      "YDS",
      "AVG",
      "TD",
      "LNG",
    ]);
    expect(defense.textContent).toContain("Will Anderson Jr.");
    expect(defense.textContent).toContain("24");
    expect(defense.textContent).toContain("46");
    expect(defense.textContent).toContain("11.5");
    expect(defense.textContent).toContain("35.0");
  });

  it("shows the profile headshot without a circular crop", () => {
    render(
      <NflTeamPreview
        data={{
          ...fixture,
          leaders: [
            {
              key: "pass_yds",
              label: "PASS",
              rank: 1,
              value: "3729",
              player_id: "4432577",
              name: "C.J. Stroud",
              last_name: "Stroud",
              headshot_url:
                "https://a.espncdn.com/i/headshots/nfl/players/full/4432577.png",
            },
          ],
        }}
        isPending={false}
        error={null}
      />,
    );

    const headshot = screen.getByTestId("nfl-team-leader-headshot-pass_yds");
    expect(headshot).not.toHaveClass("rounded-full");
    expect(headshot).toHaveClass("object-cover");
  });

  it("lets the headshot fill the bottom half of the card", () => {
    render(
      <NflTeamPreview
        data={{
          ...fixture,
          leaders: [
            {
              key: "pass_yds",
              label: "PASS",
              rank: 1,
              value: "3729",
              player_id: "4432577",
              name: "C.J. Stroud",
              last_name: "Stroud",
              headshot_url:
                "https://a.espncdn.com/i/headshots/nfl/players/full/4432577.png",
            },
          ],
        }}
        isPending={false}
        error={null}
      />,
    );

    const card = screen.getByTestId("nfl-team-leader-card-pass_yds");
    const photo = screen.getByTestId("nfl-team-leader-photo-pass_yds");
    const headshot = screen.getByTestId("nfl-team-leader-headshot-pass_yds");

    expect(card).toHaveClass("grid-rows-2", "rounded-[16px]", "border", "border-line");
    expect(photo.parentElement).toBe(card);
    expect(photo).toContainElement(headshot);
    expect(headshot).toHaveClass("h-full", "w-full");
  });

  it("links leader cards and season tables to the NFL profile", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflTeamPreview
            data={{
              ...fixture,
              leaders: [
                {
                  key: "pass_yds",
                  label: "PASS",
                  rank: 1,
                  value: "3729",
                  player_id: "4432577",
                  name: "C.J. Stroud",
                  last_name: "Stroud",
                  headshot_url: null,
                },
              ],
            }}
            isPending={false}
            error={null}
          />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
    for (const link of screen.getAllByRole("link", { name: "C.J. Stroud" })) {
      expect(link).toHaveAttribute("href", "/nfl/players/cj-stroud");
    }
    for (const link of screen.getAllByRole("link", { name: "Woody Marks" })) {
      expect(link).toHaveAttribute("href", "/nfl/players/woody-marks");
    }
    for (const link of screen.getAllByRole("link", { name: "Nico Collins" })) {
      expect(link).toHaveAttribute("href", "/nfl/players/nico-collins");
    }
    expect(screen.getByRole("link", { name: "Will Anderson Jr." })).toHaveAttribute(
      "href",
      "/nfl/players/will-anderson-jr",
    );
  });

  it("slugs the roster full name when ESPN shortName would be W. Marks", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflTeamPreview
            data={{
              ...fixture,
              roster: fixture.roster.map((row) =>
                row.player_id === "2"
                  ? { ...row, name: "Woody Marks" }
                  : row.player_id === "3"
                    ? { ...row, name: "Nico Collins" }
                    : row.player_id === "de"
                      ? { ...row, name: "Will Anderson Jr." }
                      : row,
              ),
            }}
            isPending={false}
            error={null}
          />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );

    for (const link of screen.getAllByRole("link", { name: "Woody Marks" })) {
      expect(link).toHaveAttribute("href", "/nfl/players/woody-marks");
      expect(link).not.toHaveAttribute("href", "/nfl/players/w-marks");
    }
    for (const link of screen.getAllByRole("link", { name: "Nico Collins" })) {
      expect(link).toHaveAttribute("href", "/nfl/players/nico-collins");
      expect(link).not.toHaveAttribute("href", "/nfl/players/n-collins");
    }
    expect(screen.getByRole("link", { name: "Will Anderson Jr." })).toHaveAttribute(
      "href",
      "/nfl/players/will-anderson-jr",
    );
    expect(screen.queryByRole("link", { name: "W. Marks" })).toBeNull();
  });

  it("leaves team preview names unlinked without the provider", () => {
    render(<NflTeamPreview data={fixture} isPending={false} error={null} />);
    expect(screen.getAllByText("C.J. Stroud").length).toBeGreaterThan(0);
    expect(screen.queryByRole("link", { name: "C.J. Stroud" })).toBeNull();
  });
});

