import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NbaPlayerProfilePage } from "./NbaPlayerProfilePage";

const FLAG = {
  name: "Cooper Flagg",
  slug: "cooper-flagg",
  team_abbrev: "DAL",
  team_name: "Mavericks",
  team_color: "#0064B1",
  team_alternate_color: "#BBC4CA",
  headshot_url: "https://a.espncdn.com/i/headshots/nba/players/full/5041939.png",
  bio: {
    position: "F",
    jersey: "32",
    birth_date: "2006-12-21",
    age: 20,
    height: "6'9\"",
    weight: "205 lbs",
    experience_years: 2,
  },
  season: {
    label: "2026-27",
    gp: 27,
    ppg: 26.7,
    rpg: 6.9,
    apg: 7.7,
    spg: 2.1,
    bpg: 1.0,
    mpg: 35.1,
    fg_pct: 48.9,
    fg3_pct: 30.7,
    ft_pct: 87.8,
    ts_pct: 60.8,
  },
  l10: {
    gp: 10,
    ppg: 28.4,
    rpg: 7.2,
    apg: 8.1,
    spg: 2.0,
    bpg: 1.1,
    mpg: 35.4,
    fg_pct: 50.1,
    fg3_pct: 32.2,
    ft_pct: 88.0,
    ts_pct: 61.4,
  },
  career: {
    gp: 97,
    ppg: 22.6,
    rpg: 6.7,
    apg: 5.4,
    spg: 1.5,
    bpg: 0.9,
    mpg: 33.9,
    fg_pct: 47.4,
    fg3_pct: 29.9,
    ft_pct: 84.8,
    ts_pct: 56.6,
  },
  seasons: [
    {
      label: "2026-27",
      team_abbrev: "DAL",
      gp: 27,
      ppg: 26.7,
      rpg: 6.9,
      apg: 7.7,
      spg: 2.1,
      bpg: 1.0,
      mpg: 35.1,
      fg_pct: 48.9,
      fg3_pct: 30.7,
      ft_pct: 87.8,
      ts_pct: 60.8,
    },
    {
      label: "2025-26",
      team_abbrev: "DAL",
      gp: 70,
      ppg: 21.0,
      rpg: 6.7,
      apg: 4.5,
      spg: 1.2,
      bpg: 0.9,
      mpg: 33.5,
      fg_pct: 46.8,
      fg3_pct: 29.5,
      ft_pct: 82.7,
      ts_pct: 54.8,
    },
  ],
  splits: [
    {
      title: "Overall",
      rows: [
        {
          label: "2026-27",
          gp: 27,
          mpg: 35.1,
          ppg: 26.7,
          rpg: 6.9,
          apg: 7.7,
          spg: 2.1,
          bpg: 1.0,
          fgm: 9.0,
          fga: 18.3,
          fg_pct: 48.9,
          fg3m: 1.6,
          fg3a: 5.1,
          fg3_pct: 30.7,
          ftm: 7.2,
          fta: 8.2,
          ft_pct: 87.8,
          ts_pct: 60.8,
          oreb: 1.4,
          dreb: 5.4,
          tov: 3.5,
          pf: 2.4,
        },
      ],
    },
    {
      title: "Location",
      rows: [
        {
          label: "Home",
          gp: 14,
          mpg: 35.9,
          ppg: 29.4,
          rpg: 7.0,
          apg: 8.1,
          spg: 2.3,
          bpg: 0.9,
          fgm: 10.0,
          fga: 19.3,
          fg_pct: 51.9,
          fg3m: 1.7,
          fg3a: 5.4,
          fg3_pct: 31.6,
          ftm: 7.6,
          fta: 8.6,
          ft_pct: 89.2,
          ts_pct: 63.7,
          oreb: 1.2,
          dreb: 5.8,
          tov: 3.7,
          pf: 2.6,
        },
        {
          label: "Road",
          gp: 13,
          mpg: 34.2,
          ppg: 23.8,
          rpg: 6.8,
          apg: 7.2,
          spg: 2.0,
          bpg: 1.2,
          fgm: 7.8,
          fga: 17.3,
          fg_pct: 45.3,
          fg3m: 1.4,
          fg3a: 4.7,
          fg3_pct: 29.5,
          ftm: 6.8,
          fta: 7.8,
          ft_pct: 86.3,
          ts_pct: 57.4,
          oreb: 1.7,
          dreb: 5.1,
          tov: 3.3,
          pf: 2.2,
        },
      ],
    },
  ],
  games: [
    {
      date: "2026-12-22",
      home_away: "away",
      opp: "GSW",
      wl: "W",
      team_score: 128,
      opp_score: 118,
      min: 37.19,
      pts: 29,
      reb: 8,
      oreb: 3,
      ast: 7,
      stl: 1,
      blk: 2,
      plus_minus: 9,
      tov: 4,
      pf: 2,
      fgm: 9,
      fga: 17,
      fg3m: 3,
      fg3a: 7,
      ftm: 8,
      fta: 9,
      ts_pct: 69.2,
    },
  ],
};

async function profileHeader() {
  const heading = await screen.findByRole("heading", { name: "Cooper Flagg" });
  const header = heading.closest("header");
  expect(header).not.toBeNull();
  return header as HTMLElement;
}

function renderProfile(slug = "cooper-flagg", search = "") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/nba/players/${slug}${search}`]}>
        <Routes>
          <Route
            path="/nba/players/:playerSlug"
            element={<NbaPlayerProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NbaPlayerProfilePage", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the five sections in order", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => FLAG });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Overview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Recents" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Stats" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Splits" })).toBeInTheDocument();
    const header = screen.getByRole("heading", { name: "Cooper Flagg" }).closest("header");
    expect(header).toHaveClass("rounded-[16px]", "border", "border-line");
    expect(header).not.toHaveClass("rounded-none");
    expect(header?.className).not.toMatch(/-mx-4/);
    expect(header).toHaveStyle({ backgroundColor: "#BBC4CA" });
    expect(screen.getAllByText("Mavericks").length).toBeGreaterThan(0);
    expect(screen.queryByRole("status", { name: "Live" })).not.toBeInTheDocument();
    expect(screen.getByText("Position")).toBeInTheDocument();
    expect(screen.getByText("2026-27 Regular Season")).toBeInTheDocument();
    expect(screen.getByText("Career Regular Season")).toBeInTheDocument();
    expect(screen.getByText("Latest Performance")).toBeInTheDocument();
    expect(screen.getByText("Last 5 Games")).toBeInTheDocument();
    const headings = screen.getAllByRole("heading").map((node) => node.textContent);
    expect(headings).toEqual([
      "Cooper Flagg",
      "2026-27 Regular Season",
      "Career Regular Season",
      "Latest Performance",
      "Last 5 Games",
    ]);
    expect(screen.getByText("8 (3)")).toBeInTheDocument();
    expect(screen.getByText("+9")).toBeInTheDocument();
    expect(screen.getByText("9/17")).toBeInTheDocument();
    expect(screen.getAllByText("W 128-118").length).toBeGreaterThan(0);
    expect(screen.getByText("Tue, Dec 22")).toBeInTheDocument();
    expect(screen.getByText("Dec 21, 2006")).toBeInTheDocument();
    const lastFive = screen.getByRole("heading", { name: "Last 5 Games" }).closest("section");
    expect(lastFive).not.toBeNull();
    const lastFiveStats = within(lastFive as HTMLElement);
    expect(lastFiveStats.getAllByText(/^(MIN|PTS|REB|AST|3PM)$/).map((node) => node.textContent)).toEqual([
      "MIN",
      "PTS",
      "REB",
      "AST",
    ]);
    expect(lastFiveStats.getByText("37")).toBeInTheDocument();
    expect(lastFiveStats.queryByText("3PM")).not.toBeInTheDocument();
    for (const title of [
      "2026-27 Regular Season",
      "Career Regular Season",
      "Latest Performance",
      "Last 5 Games",
    ]) {
      expect(screen.getByRole("heading", { name: title })).toHaveClass(
        "font-[family-name:var(--font-ui)]",
        "tracking-normal",
      );
    }
  });

  it("shows each season average on the Stats tab", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => FLAG });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Stats" }));
    expect(screen.getByRole("tab", { name: "Stats" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
    expect(screen.getByText("2026-27")).toBeInTheDocument();
    expect(screen.getByText("2025-26")).toBeInTheDocument();
    const stats = screen.getByRole("heading", { name: "Career averages" }).closest("section");
    expect(stats).not.toBeNull();
    expect(within(stats as HTMLElement).getByText("21.0")).toBeInTheDocument();
    expect(within(stats as HTMLElement).getByText("70")).toBeInTheDocument();
  });

  it("switches between basic and advanced stats beside Career averages", async () => {
    const user = userEvent.setup();
    const profile = {
      ...FLAG,
      seasons: [
        {
          ...FLAG.seasons[0],
          advanced: {
            gp: 24,
            min: 32.8,
            off_rtg: 112.7,
            def_rtg: 112.4,
            net_rtg: 0.3,
            ast_pct: 31.5,
            ast_to: 2.69,
            ast_ratio: 27.5,
            oreb_pct: 1.6,
            dreb_pct: 17.7,
            reb_pct: 10.1,
            to_ratio: 10.2,
            efg_pct: 58.4,
            ts_pct: 61.2,
            usg_pct: 22.9,
            pace: 99.04,
            pie: 14.8,
          },
        },
        { ...FLAG.seasons[1], advanced: null },
      ],
    };
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => profile });
    renderProfile();
    await screen.findByRole("heading", { name: "Cooper Flagg" });
    expect(screen.queryByRole("group", { name: "Stat view" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Stats" }));

    const heading = screen.getByRole("heading", { name: "Career averages" });
    const group = screen.getByRole("group", { name: "Stat view" });
    expect(heading.parentElement).toBe(group.parentElement);
    const basic = within(group).getByRole("button", { name: "Basic" });
    const advanced = within(group).getByRole("button", { name: "Advanced" });
    expect(basic).toHaveAttribute("aria-pressed", "true");
    expect(advanced).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("columnheader", { name: "PPG" })).toBeInTheDocument();

    advanced.focus();
    await user.keyboard("{Enter}");
    expect(advanced).toHaveAttribute("aria-pressed", "true");
    expect(basic).toHaveAttribute("aria-pressed", "false");
    expect(screen.queryByRole("columnheader", { name: "PPG" })).not.toBeInTheDocument();
    const table = screen.getByRole("table");
    const headers = within(table).getAllByRole("columnheader").map((cell) => cell.textContent);
    const rows = within(table).getAllByRole("row");
    const current = within(rows[1]).getAllByRole("cell");
    const previous = within(rows[2]).getAllByRole("cell");
    expect(headers).toEqual([
      "Season", "GP", "MIN", "OffRtg", "DefRtg", "NetRtg", "AST%", "AST/TO",
      "AST Ratio", "OREB%", "DREB%", "REB%", "TO Ratio", "eFG%", "TS%",
      "USG%", "PACE", "PIE",
    ]);
    expect(current.map((cell) => cell.textContent)).toEqual([
      "2026-27", "24", "32.8", "112.7", "112.4", "0.3", "31.5", "2.69",
      "27.5", "1.6", "17.7", "10.1", "10.2", "58.4", "61.2", "22.9",
      "99.04", "14.8",
    ]);
    expect(previous[0]).toHaveTextContent("2025-26");
    expect(previous[headers.indexOf("eFG%")]).toHaveTextContent("—");

    await user.click(basic);
    expect(screen.getByRole("columnheader", { name: "PPG" })).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "eFG%" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Splits" }));
    expect(screen.queryByRole("group", { name: "Stat view" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Location" })).toBeInTheDocument();
  });

  it("keeps the Season column above stats when advanced career averages scroll", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        seasons: [
          {
            ...FLAG.seasons[0],
            advanced: {
              gp: 24,
              min: 32.8,
              off_rtg: 112.7,
              def_rtg: 112.4,
              net_rtg: 0.3,
              ast_pct: 31.5,
              ast_to: 2.69,
              ast_ratio: 27.5,
              oreb_pct: 1.6,
              dreb_pct: 17.7,
              reb_pct: 10.1,
              to_ratio: 10.2,
              efg_pct: 58.4,
              ts_pct: 61.2,
              usg_pct: 22.9,
              pace: 99.04,
              pie: 14.8,
            },
          },
          { ...FLAG.seasons[1], advanced: null },
        ],
      }),
    });
    renderProfile();
    await screen.findByRole("heading", { name: "Cooper Flagg" });
    await user.click(screen.getByRole("tab", { name: "Stats" }));
    await user.click(screen.getByRole("button", { name: "Advanced" }));

    const seasonHeader = screen.getByRole("columnheader", { name: "Season" });
    const seasonCells = screen.getAllByRole("cell", { name: /202[56]-2[67]/ });
    expect(seasonHeader).toHaveClass("sticky", "left-0", "z-10", "bg-c2");
    expect(screen.getByRole("columnheader", { name: "GP" })).not.toHaveClass("z-10");
    for (const cell of seasonCells) {
      expect(cell).toHaveClass("sticky", "left-0", "z-10", "bg-c2");
    }
  });

  it("shows season averages, L10, and every season game on Recents", async () => {
    const user = userEvent.setup();
    const games = [
      FLAG.games[0],
      {
        ...FLAG.games[0],
        date: "2026-12-19",
        home_away: "home" as const,
        opp: "CHI",
        team_score: 140,
        opp_score: 120,
        pts: 48,
      },
      {
        ...FLAG.games[0],
        date: "2026-12-17",
        opp: "LAL",
        pts: 22,
      },
      {
        ...FLAG.games[0],
        date: "2026-12-15",
        opp: "PHX",
        pts: 18,
      },
      {
        ...FLAG.games[0],
        date: "2026-12-13",
        opp: "SAC",
        pts: 31,
      },
      {
        ...FLAG.games[0],
        date: "2026-12-11",
        opp: "DET",
        pts: 25,
      },
    ];
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ ...FLAG, games }),
    });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    const lastFive = screen.getByRole("heading", { name: "Last 5 Games" }).closest("section");
    expect(lastFive).not.toBeNull();
    expect(within(lastFive as HTMLElement).getByText("CHI")).toBeInTheDocument();
    expect(within(lastFive as HTMLElement).queryByText("DET")).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Recents" }));
    expect(screen.getByRole("tab", { name: "Recents" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
    const headings = screen.getAllByRole("heading").map((node) => node.textContent);
    expect(headings).toEqual(["Cooper Flagg", "Game Logs"]);
    const averages = screen.getByRole("table", { name: "Season and L10 averages" });
    const averageRows = within(averages).getAllByRole("row");
    expect(averageRows).toHaveLength(3);
    expect(within(averageRows[1]).getByRole("rowheader")).toHaveTextContent("Regular Season");
    expect(within(averageRows[1]).getByText("26.7")).toBeInTheDocument();
    expect(within(averageRows[2]).getByRole("rowheader")).toHaveTextContent("L10");
    expect(within(averageRows[2]).getByText("28.4")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "L10" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "2026-27 Regular Season" })).not.toBeInTheDocument();
    const logs = screen.getByRole("heading", { name: "Game Logs" }).closest("section");
    expect(logs).not.toBeNull();
    const table = within(logs as HTMLElement).getByRole("table");
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(7);
    expect(within(rows[1]).getByText("Tue, Dec 22")).toBeInTheDocument();
    expect(within(rows[6]).getByText("Fri, Dec 11")).toBeInTheDocument();
    expect(within(table).getByText("MIN")).toBeInTheDocument();
  });

  it("opens Recents from the query string", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => FLAG });
    renderProfile("cooper-flagg", "?tab=recents");
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Recents" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("rowheader", { name: "L10" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Game Logs" })).toBeInTheDocument();
  });

  it("shows season split tables on the Splits tab", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => FLAG });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Splits" }));
    expect(screen.getByRole("tab", { name: "Splits" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Location" })).toBeInTheDocument();
    expect(screen.getByText("Home")).toBeInTheDocument();
    expect(screen.getByText("Road")).toBeInTheDocument();
    const location = screen.getByRole("heading", { name: "Location" }).closest("section");
    expect(location).not.toBeNull();
    expect(within(location as HTMLElement).getByText("29.4")).toBeInTheDocument();
  });

  it("does not show a next-game vs or @ line in the header", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        next_game: {
          opp: "SAC",
          opp_name: "Sacramento Kings",
          home_away: "home",
          status: "live",
        },
      }),
    });
    renderProfile();
    const header = await profileHeader();
    expect(within(header).queryByText(/^(vs|@)\s/)).not.toBeInTheDocument();
    expect(within(header).queryByText("vs Kings")).not.toBeInTheDocument();
    expect(within(header).queryByText("@ Kings")).not.toBeInTheDocument();
    expect(within(header).queryByRole("status", { name: "Live" })).not.toBeInTheDocument();
  });

  it("shows season averages and career changes in the header boxes", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        season: { ...FLAG.season, ppg: 21.3, rpg: 13.4, apg: 4.1 },
        career: { ...FLAG.career, ppg: 22.7, rpg: 11.2, apg: 4.1 },
      }),
    });
    renderProfile();
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("PPG")).toBeInTheDocument();
    expect(boxes.getByText("RPG")).toBeInTheDocument();
    expect(boxes.getByText("APG")).toBeInTheDocument();
    expect(boxes.getByText("21.3")).toBeInTheDocument();
    expect(boxes.getByText("13.4")).toBeInTheDocument();
    expect(boxes.getByText("4.1")).toBeInTheDocument();
    expect(
      boxes.getByLabelText("21.3 points per game, down 1.4 from career"),
    ).toHaveTextContent("▼ 1.4");
    expect(
      boxes.getByLabelText("13.4 rebounds per game, up 2.2 from career"),
    ).toHaveTextContent("▲ 2.2");
    expect(
      boxes.getByLabelText("4.1 assists per game, unchanged from career"),
    ).toHaveTextContent("0.0");
    expect(boxes.getByText("This season vs career")).toBeInTheDocument();
    expect(boxes.getByText("▼")).toHaveAttribute("aria-hidden", "true");
    expect(boxes.getByText("▲")).toHaveAttribute("aria-hidden", "true");
    expect(
      boxes.getByLabelText("21.3 points per game, down 1.4 from career")
        .firstElementChild,
    ).toHaveAttribute("aria-hidden", "true");
  });

  it("hides career changes for a rookie", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        bio: { ...FLAG.bio, experience_years: 0 },
      }),
    });
    renderProfile();
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("26.7")).toBeInTheDocument();
    expect(boxes.getByText("6.9")).toBeInTheDocument();
    expect(boxes.getByText("7.7")).toBeInTheDocument();
    expect(boxes.getByText("This season")).toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
    expect(boxes.queryByText(/^[▲▼]/)).not.toBeInTheDocument();
  });

  it("hides career changes when career averages are missing", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        career: null,
      }),
    });
    renderProfile();
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("26.7")).toBeInTheDocument();
    expect(boxes.getByText("This season")).toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
    expect(boxes.queryByText(/^[▲▼]/)).not.toBeInTheDocument();
  });

  it("shows career averages when the player has no season games", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        season: null,
        games: [],
      }),
    });
    renderProfile();
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("22.6")).toBeInTheDocument();
    expect(boxes.getByText("6.7")).toBeInTheDocument();
    expect(boxes.getByText("5.4")).toBeInTheDocument();
    expect(boxes.getByText("Career")).toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
    expect(boxes.queryByText(/^[▲▼]/)).not.toBeInTheDocument();
  });

  it("hides the header boxes when season and career averages are missing", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        season: null,
        career: null,
        games: [],
      }),
    });
    renderProfile();
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.queryByText("PPG")).not.toBeInTheDocument();
    expect(boxes.queryByText("This season")).not.toBeInTheDocument();
    expect(boxes.queryByText("Career")).not.toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
  });

  it("shows an em dash and no change when one header stat is missing", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        season: { ...FLAG.season, rpg: null },
      }),
    });
    renderProfile();
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("26.7")).toBeInTheDocument();
    expect(boxes.getByText("—")).toBeInTheDocument();
    expect(boxes.getByText("7.7")).toBeInTheDocument();
    expect(boxes.queryByLabelText(/rebounds per game, (up|down|unchanged)/)).not.toBeInTheDocument();
    expect(boxes.getByLabelText("rebounds per game unavailable")).toBeInTheDocument();
  });

  it("omits a missing position or jersey from the header line", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        bio: { ...FLAG.bio, position: null },
      }),
    });
    const { unmount } = renderProfile();
    let header = await profileHeader();
    expect(within(header).getByText("#32")).toBeInTheDocument();
    expect(within(header).queryByText("F · #32")).not.toBeInTheDocument();
    expect(within(header).queryByText(/·/)).not.toBeInTheDocument();
    unmount();

    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        bio: { ...FLAG.bio, jersey: null },
      }),
    });
    renderProfile();
    header = await profileHeader();
    expect(within(header).getByText("F")).toBeInTheDocument();
    expect(within(header).queryByText(/·/)).not.toBeInTheDocument();
  });

  it("shows only the team pill when bio is missing", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        bio: null,
      }),
    });
    renderProfile();
    const header = await profileHeader();
    expect(within(header).getByText("Mavericks")).toBeInTheDocument();
    expect(within(header).queryByText("F · #32")).not.toBeInTheDocument();
    expect(within(header).queryByText("#32")).not.toBeInTheDocument();
  });

  it("puts the team pill and position on the same header row", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => FLAG });
    renderProfile();
    const header = await profileHeader();
    const pill = within(header).getByText("Mavericks");
    const meta = within(header).getByText("F · #32");
    expect(pill.parentElement).toBe(meta.parentElement);
    const name = within(header).getByRole("heading", { name: "Cooper Flagg" });
    expect(name.parentElement).not.toBe(pill.parentElement);
  });

  it("shows Rookie for zero years of experience", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        bio: { ...FLAG.bio, experience_years: 0 },
      }),
    });
    renderProfile();
    expect(await screen.findByText("Rookie")).toBeInTheDocument();
  });

  it("hides bio and keeps empty season and career cards", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...FLAG,
        bio: null,
        season: null,
        career: null,
        l10: null,
        games: [],
      }),
    });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    expect(screen.queryByText("Position")).not.toBeInTheDocument();
    expect(screen.getAllByText("No games this season").length).toBeGreaterThan(0);
    expect(screen.getByText("Career stats unavailable")).toBeInTheDocument();
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
    expect(screen.getByText("Last 5 Games")).toBeInTheDocument();
  });

  it("shows Player not found on 404", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 404, json: async () => ({}) });
    renderProfile("nobody-here");
    expect(await screen.findByText("Player not found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "← Back" })).toBeInTheDocument();
  });

  it("shows Unable to load player on other errors", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 502, json: async () => ({}) });
    renderProfile();
    expect(await screen.findByText("Unable to load player")).toBeInTheDocument();
  });

  it("lists upcoming props under Career Regular Season", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/props/board")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            as_of: "2099-01-01T00:00:00Z",
            warnings: [],
            rows: [
              propRow({ stat: "points", side: "over", line: 24.5, season_avg: 26.7 }),
              propRow({
                stat: "points",
                side: "under",
                line: 24.5,
                season_avg: 26.7,
                market_label: "Under 24.5 Points",
              }),
              propRow({
                stat: "rebounds",
                side: "over",
                line: 6.5,
                season_avg: 6.9,
                market_label: "Over 6.5 Rebounds",
              }),
            ],
          }),
        };
      }
      return { ok: true, status: 200, json: async () => FLAG };
    });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    const career = screen.getByRole("heading", { name: "Career Regular Season" });
    const props = await screen.findByRole("heading", { name: "Props" });
    expect(
      career.compareDocumentPosition(props) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const box = props.closest("section") as HTMLElement;
    expect(within(box).queryByText("Bookmaker")).not.toBeInTheDocument();
    expect(within(box).getByRole("button", { name: "Bookmaker" })).toHaveTextContent(
      "PrizePicks",
    );
    expect(within(box).getByText("Points")).toBeInTheDocument();
    expect(within(box).getByText("24.5")).toBeInTheDocument();
    expect(within(box).getByText("26.7")).toBeInTheDocument();
    expect(within(box).getByText("Rebounds")).toBeInTheDocument();
    expect(within(box).getByText("6.5")).toBeInTheDocument();
    expect(within(box).getAllByText("O -137").length).toBeGreaterThan(0);
    expect(within(box).getAllByText("U -137").length).toBeGreaterThan(0);
  });

  it("stacks over and under odds in the props box", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/props/board")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            as_of: "2099-01-01T00:00:00Z",
            warnings: [],
            rows: [
              propRow({
                stat: "points",
                side: "over",
                line: 25.5,
                season_avg: 26.7,
                anchor: {
                  book: "prizepicks",
                  american: -128,
                  url: null,
                  line: 25.5,
                  devig_pct: null,
                  over_american: -128,
                  under_american: 100,
                },
              }),
            ],
          }),
        };
      }
      return { ok: true, status: 200, json: async () => FLAG };
    });
    renderProfile();
    const props = await screen.findByRole("heading", { name: "Props" });
    const box = props.closest("section") as HTMLElement;
    const over = within(box).getByText("O -128");
    const under = within(box).getByText("U +100");
    expect(over.compareDocumentPosition(under) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(box).queryByText("O -128 / U +100")).not.toBeInTheDocument();
  });

  it("hides the props box when the player has no lines", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/props/board")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ as_of: "2099-01-01T00:00:00Z", warnings: [], rows: [] }),
        };
      }
      return { ok: true, status: 200, json: async () => FLAG };
    });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Cooper Flagg" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Props" })).not.toBeInTheDocument();
  });

  it("switches the props bookmaker", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/props/board")) {
        const draftkings = url.includes("book=draftkings");
        return {
          ok: true,
          status: 200,
          json: async () => ({
            as_of: "2099-01-01T00:00:00Z",
            warnings: [],
            rows: [
              propRow({
                stat: "points",
                side: "over",
                line: draftkings ? 25.5 : 24.5,
                season_avg: 26.7,
                anchor: {
                  book: draftkings ? "draftkings" : "prizepicks",
                  american: draftkings ? -110 : -137,
                  url: null,
                  line: draftkings ? 25.5 : 24.5,
                  devig_pct: null,
                  over_american: draftkings ? -110 : -137,
                  under_american: draftkings ? -110 : -137,
                },
              }),
            ],
          }),
        };
      }
      return { ok: true, status: 200, json: async () => FLAG };
    });
    renderProfile();
    const props = await screen.findByRole("heading", { name: "Props" });
    const box = props.closest("section") as HTMLElement;
    expect(within(box).getByText("24.5")).toBeInTheDocument();
    await user.click(within(box).getByRole("button", { name: "Bookmaker" }));
    const list = screen.getByRole("listbox", { name: "Bookmaker" });
    expect(within(list).getByRole("option", { name: "DraftKings" }).querySelector("svg")).not.toBeNull();
    expect(within(list).getByRole("option", { name: "PrizePicks" }).querySelector("svg")).not.toBeNull();
    await user.click(within(list).getByRole("option", { name: "DraftKings" }));
    expect(await within(box).findByText("25.5")).toBeInTheDocument();
    expect(within(box).getByText("O -110")).toBeInTheDocument();
    expect(within(box).getByText("U -110")).toBeInTheDocument();
    expect(within(box).getByRole("button", { name: "Bookmaker" })).toHaveTextContent(
      "DraftKings",
    );
  });
});

function propRow(
  over: Partial<{
    stat: string;
    side: "over" | "under";
    line: number;
    season_avg: number;
    market_label: string;
    anchor: {
      book: string;
      american: number;
      url: null;
      line: number;
      devig_pct: null;
      over_american: number;
      under_american: number;
    };
  }> = {},
) {
  const line = over.line ?? 24.5;
  return {
    player_name: "Cooper Flagg",
    player_key: "cooper flagg",
    headshot_url: null,
    team_abbrev: "DAL",
    opponent_abbrev: "SAC",
    home_away: "away",
    stat: over.stat ?? "points",
    market_label: over.market_label ?? "Over 24.5 Points",
    side: over.side ?? "over",
    line,
    game_id: "401910200",
    game_start_at: "2099-12-24T03:00:00Z",
    anchor: over.anchor ?? {
      book: "prizepicks",
      american: -137,
      url: null,
      line,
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
    hit_l5: null,
    hit_l10: null,
    hit_l15: null,
    hit_h2h: null,
    hits_l10: null,
    hits_h2h: null,
    last10: [],
    season_avg: over.season_avg ?? 26.7,
    l10_avg: null,
    l10_span_days: null,
    l10_missed: null,
  };
}
