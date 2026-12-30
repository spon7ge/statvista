import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nflPropBoardQueryKey } from "@/features/nfl/hooks/useNflPropBoard";
import { NflPlayerProfilePage } from "./NflPlayerProfilePage";

const QB_STATS = {
  cmp: 320,
  att: 480,
  cmp_pct: 66.7,
  pass_yds: 3600,
  pass_td: 24,
  ints: 8,
  rtg: 98.4,
  rush_att: 40,
  rush_yds: 180,
  avg: null,
  rush_td: 1,
  rec: null,
  tgt: null,
  rec_yds: null,
  rec_td: null,
  tkl: null,
  ast: null,
  comb: null,
  sack: null,
  tfl: null,
  pd: null,
  fgm: null,
  fga: null,
  fg_pct: null,
  lng: null,
  xpm: null,
  xpa: null,
  pts: null,
  punts: null,
  punt_yds: null,
  ret: null,
  ret_yds: null,
  ret_td: null,
};

const WR_STATS = {
  ...QB_STATS,
  cmp: null,
  att: null,
  cmp_pct: null,
  pass_yds: null,
  pass_td: null,
  ints: null,
  rtg: null,
  rush_att: null,
  rush_yds: null,
  rush_td: null,
  rec: 80,
  tgt: 110,
  rec_yds: 1200,
  avg: 15.0,
  rec_td: 8,
};

const STROUD = {
  name: "C.J. Stroud",
  slug: "cj-stroud",
  team_abbrev: "HOU",
  team_name: "Texans",
  team_color: "#021018",
  team_alternate_color: "#eb0028",
  headshot_url: "https://a.espncdn.com/i/headshots/nfl/players/full/4432577.png",
  position_group: "qb",
  bio: {
    position: "QB",
    jersey: "7",
    birth_date: "2001-10-03",
    age: 25,
    height: "6'3\"",
    weight: "218 lbs",
    experience_years: 3,
  },
  season: { label: "2026", gp: 16, ...QB_STATS },
  career: { gp: 50, ...QB_STATS, pass_yds: 11000, cmp: 980 },
  l10: { label: "L10", gp: 10, ...QB_STATS, pass_yds: 2115 },
  seasons: [
    { label: "2026", team_abbrev: "HOU", gp: 16, ...QB_STATS },
    {
      label: "2025",
      team_abbrev: "HOU",
      gp: 17,
      ...QB_STATS,
      pass_yds: 4100,
      cmp: 360,
    },
  ],
  splits: [
    {
      title: "Overall",
      rows: [{ label: "2026", gp: 16, ...QB_STATS }],
    },
    {
      title: "Location",
      rows: [
        { label: "Home", gp: 8, ...QB_STATS, pass_yds: 1900 },
        { label: "Road", gp: 8, ...QB_STATS, pass_yds: 1700 },
      ],
    },
  ],
  games: [
    {
      date: "2027-01-16",
      week: 19,
      home_away: "away",
      opp: "KC",
      wl: "W",
      team_score: 24,
      opp_score: 17,
      ...QB_STATS,
      cmp: 24,
      att: 34,
      cmp_pct: 70.6,
      pass_yds: 310,
      pass_td: 2,
      ints: 0,
      rtg: 112.4,
      rush_att: 3,
      rush_yds: 12,
      rush_td: 0,
    },
  ],
  next_game: null,
};

const COLLINS = {
  name: "Nico Collins",
  slug: "nico-collins",
  team_abbrev: "HOU",
  team_name: "Texans",
  team_color: "#021018",
  team_alternate_color: "#eb0028",
  headshot_url: "https://a.espncdn.com/i/headshots/nfl/players/full/4258173.png",
  position_group: "wr",
  bio: {
    position: "WR",
    jersey: "12",
    birth_date: "1999-03-19",
    age: 27,
    height: "6'4\"",
    weight: "222 lbs",
    experience_years: 5,
  },
  season: { label: "2026", gp: 16, ...WR_STATS },
  career: { gp: 70, ...WR_STATS, rec: 320, rec_yds: 4500 },
  l10: { label: "L10", gp: 10, ...WR_STATS, rec_yds: 920 },
  seasons: [{ label: "2026", team_abbrev: "HOU", gp: 16, ...WR_STATS }],
  splits: [
    {
      title: "Overall",
      rows: [{ label: "2026", gp: 16, ...WR_STATS }],
    },
  ],
  games: [
    {
      date: "2026-09-13",
      week: 1,
      home_away: "home",
      opp: "PHI",
      wl: "W",
      team_score: 27,
      opp_score: 20,
      ...WR_STATS,
      rec: 6,
      tgt: 9,
      rec_yds: 90,
      avg: 15.0,
      rec_td: 1,
    },
  ],
  next_game: null,
};

const fetchMock = vi.fn();

function payloadFor(slug: string) {
  if (slug === "nico-collins") return COLLINS;
  return STROUD;
}

function mountPage(slug = "cj-stroud", search = "") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/nfl/players/${slug}${search}`]}>
        <Routes>
          <Route
            path="/nfl/players/:playerSlug"
            element={<NflPlayerProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

async function waitForBoardSettled(client: QueryClient, book = "prizepicks") {
  await waitFor(() => {
    const status = client.getQueryState(nflPropBoardQueryKey(book))?.status;
    expect(status === "success" || status === "error").toBe(true);
  });
}

async function profileHeader(name = "C.J. Stroud") {
  const heading = await screen.findByRole("heading", { name });
  const header = heading.closest("header");
  expect(header).not.toBeNull();
  return header as HTMLElement;
}

function renderPage(slug = "cj-stroud", search = "", status = 200) {
  fetchMock.mockResolvedValue(
    status === 200
      ? { ok: true, status: 200, json: async () => payloadFor(slug) }
      : { ok: false, status, json: async () => ({}) },
  );
  return mountPage(slug, search);
}

describe("NflPlayerProfilePage", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the QB overview", async () => {
    renderPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getAllByText("YDS").length).toBeGreaterThan(0);
    expect(screen.getByRole("tab", { name: "Overview" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Recents" })).toBeInTheDocument();
    expect(screen.getAllByText("CMP").length).toBeGreaterThan(0);
    expect(screen.getAllByText("RTG").length).toBeGreaterThan(0);
    expect(screen.getByText("2026 Regular Season")).toBeInTheDocument();
    expect(screen.getByText("Career Regular Season")).toBeInTheDocument();
    expect(screen.getByText("Latest Performance")).toBeInTheDocument();
    expect(screen.getByText("Last 5 Games")).toBeInTheDocument();
    expect(screen.getAllByText("Texans").length).toBeGreaterThan(0);
    expect(screen.queryByRole("heading", { name: "Props" })).not.toBeInTheDocument();
    const lastFive = screen.getByRole("heading", { name: "Last 5 Games" }).closest("section");
    expect(lastFive).not.toBeNull();
    expect(
      within(lastFive as HTMLElement)
        .getAllByText(/^(CMP|YDS|TD|INT)$/)
        .map((node) => node.textContent),
    ).toEqual(["CMP", "YDS", "TD", "INT"]);
  });

  it("renders WR receiving labels", async () => {
    renderPage("nico-collins");
    expect(await screen.findByRole("heading", { name: "Nico Collins" })).toBeInTheDocument();
    expect(screen.getAllByText("REC").length).toBeGreaterThan(0);
    expect(screen.getAllByText("TGT").length).toBeGreaterThan(0);
    const lastFive = screen.getByRole("heading", { name: "Last 5 Games" }).closest("section");
    expect(
      within(lastFive as HTMLElement)
        .getAllByText(/^(REC|YDS|TD|TGT)$/)
        .map((node) => node.textContent),
    ).toEqual(["REC", "YDS", "TD", "TGT"]);
  });

  it("opens Stats from the query string", async () => {
    renderPage("cj-stroud", "?tab=stats");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Stats" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("2025")).toBeInTheDocument();
    expect(screen.getByText("4100")).toBeInTheDocument();
  });

  it("switches between basic and position-specific advanced stats", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        seasons: [
          {
            ...STROUD.seasons[0],
            advanced: { pass_yards_per_att: 7.5, pass_td_pct: 5.0, epa: 80.2, cpoe: -1.3 },
          },
          { ...STROUD.seasons[1], advanced: null },
        ],
      }),
    });
    mountPage("cj-stroud", "?tab=stats");
    const heading = await screen.findByRole("heading", { name: "Career averages" });
    const group = screen.getByRole("group", { name: "Stat view" });
    expect(heading.parentElement).toBe(group.parentElement);
    const basic = within(group).getByRole("button", { name: "Basic" });
    const advanced = within(group).getByRole("button", { name: "Advanced" });
    expect(basic).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("columnheader", { name: "CMP" })).toBeInTheDocument();

    advanced.focus();
    await user.keyboard(" ");
    expect(advanced).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByRole("columnheader", { name: "CMP" })).not.toBeInTheDocument();
    const table = screen.getByRole("table");
    const headers = within(table).getAllByRole("columnheader").map((cell) => cell.textContent);
    const rows = within(table).getAllByRole("row");
    const current = within(rows[1]).getAllByRole("cell");
    const previous = within(rows[2]).getAllByRole("cell");
    expect(current[headers.indexOf("Y/A")]).toHaveTextContent("7.5");
    expect(current[headers.indexOf("EPA")]).toHaveTextContent("80.2");
    expect(current[headers.indexOf("CPOE")]).toHaveTextContent("-1.3");
    expect(previous[headers.indexOf("EPA")]).toHaveTextContent("—");

    await user.click(basic);
    expect(screen.getByRole("columnheader", { name: "CMP" })).toBeInTheDocument();
  });

  it("shows receiving advanced stats for a wide receiver", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...COLLINS,
        seasons: [{ ...COLLINS.seasons[0], advanced: { catch_pct: 72.7 } }],
      }),
    });
    mountPage("nico-collins", "?tab=stats");
    await screen.findByRole("heading", { name: "Career averages" });
    await user.click(screen.getByRole("button", { name: "Advanced" }));
    expect(screen.getByRole("columnheader", { name: "CATCH%" })).toBeInTheDocument();
    expect(screen.getByText("72.7")).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "CPOE" })).not.toBeInTheDocument();
  });

  it("shows season totals, L10, and every season game on Recents", async () => {
    const user = userEvent.setup();
    const games = [1, 2, 3, 4, 5, 6].map((week) => ({
      ...STROUD.games[0],
      week,
      date: `2026-09-${String(6 + week).padStart(2, "0")}`,
      opp: week === 6 ? "MIN" : "PHI",
      pass_yds: 200 + week,
    }));
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ ...STROUD, games }),
    });
    mountPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    const lastFive = screen.getByRole("heading", { name: "Last 5 Games" }).closest("section");
    expect(lastFive).not.toBeNull();
    expect(within(lastFive as HTMLElement).queryByText("MIN")).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Recents" }));
    expect(screen.getByRole("tab", { name: "Recents" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
    const headings = screen.getAllByRole("heading").map((node) => node.textContent);
    expect(headings).toEqual(["C.J. Stroud", "Game Logs"]);
    const averages = screen.getByRole("table", { name: "Season and L10 averages" });
    const averageRows = within(averages).getAllByRole("row");
    expect(averageRows).toHaveLength(3);
    expect(within(averageRows[1]).getByRole("rowheader")).toHaveTextContent("Regular Season");
    expect(within(averageRows[1]).getByText("3600")).toBeInTheDocument();
    expect(within(averageRows[2]).getByRole("rowheader")).toHaveTextContent("L10");
    expect(within(averageRows[2]).getByText("2115")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "L10" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "2026 Regular Season" })).not.toBeInTheDocument();
    const logs = screen.getByRole("heading", { name: "Game Logs" }).closest("section");
    expect(logs).not.toBeNull();
    const table = within(logs as HTMLElement).getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(7);
    expect(within(table).getByText("at MIN")).toBeInTheDocument();
    expect(within(table).getAllByText("YDS").length).toBeGreaterThan(0);
  });

  it("opens Recents from the query string", async () => {
    renderPage("cj-stroud", "?tab=recents");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Recents" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("rowheader", { name: "L10" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Game Logs" })).toBeInTheDocument();
  });

  it("opens Splits from the query string", async () => {
    renderPage("cj-stroud", "?tab=splits");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Splits" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("heading", { name: "Location" })).toBeInTheDocument();
    expect(screen.getByText("Home")).toBeInTheDocument();
    expect(screen.getByText("Road")).toBeInTheDocument();
  });

  it("centers Stats and Splits section titles", async () => {
    const user = userEvent.setup();
    renderPage("cj-stroud", "?tab=stats");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Career averages" })).toHaveClass("text-center");
    await user.click(screen.getByRole("tab", { name: "Splits" }));
    expect(screen.getByRole("heading", { name: "Overall" })).toHaveClass("text-center");
    expect(screen.getByRole("heading", { name: "Location" })).toHaveClass("text-center");
  });

  it("shows each season on the Stats tab", async () => {
    const user = userEvent.setup();
    renderPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Stats" }));
    expect(screen.getByRole("tab", { name: "Stats" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
    expect(screen.getByText("2026")).toBeInTheDocument();
    expect(screen.getByText("2025")).toBeInTheDocument();
  });

  it("uses the same brighter team color as the game tab", async () => {
    renderPage();
    const header = await profileHeader();
    expect(header).toHaveStyle({ backgroundColor: "#eb0028" });
  });

  it("does not show a next-game vs or @ line in the header", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        next_game: {
          opp: "PHI",
          opp_name: "Philadelphia Eagles",
          home_away: "away",
          status: "live",
        },
      }),
    });
    mountPage("cj-stroud");
    const header = await profileHeader();
    expect(within(header).queryByText(/^(vs|@)\s/)).not.toBeInTheDocument();
    expect(within(header).queryByText("vs Eagles")).not.toBeInTheDocument();
    expect(within(header).queryByText("@ Eagles")).not.toBeInTheDocument();
    expect(within(header).queryByRole("status", { name: "Live" })).not.toBeInTheDocument();
  });

  it("shows QB season averages and career changes in the header boxes", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        season: {
          ...STROUD.season,
          gp: 16,
          pass_yds: 3600,
          pass_td: 24,
          rtg: 98.4,
        },
        career: {
          ...STROUD.career,
          gp: 50,
          pass_yds: 11000,
          pass_td: 20,
          rtg: 96.2,
        },
      }),
    });
    mountPage("cj-stroud");
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("YDS/G")).toBeInTheDocument();
    expect(boxes.getByText("TD/G")).toBeInTheDocument();
    expect(boxes.getByText("RTG")).toBeInTheDocument();
    expect(boxes.getByText("225.0")).toBeInTheDocument();
    expect(boxes.getByText("1.5")).toBeInTheDocument();
    expect(boxes.getByText("98.4")).toBeInTheDocument();
    expect(
      boxes.getByLabelText("225.0 passing yards per game, up 5.0 from career"),
    ).toHaveTextContent("▲ 5.0");
    expect(
      boxes.getByLabelText("1.5 passing touchdowns per game, up 1.1 from career"),
    ).toHaveTextContent("▲ 1.1");
    expect(
      boxes.getByLabelText("98.4 passer rating, up 2.2 from career"),
    ).toHaveTextContent("▲ 2.2");
    expect(boxes.getByText("This season vs career")).toBeInTheDocument();
    expect(boxes.getByText("QB · #7")).toBeInTheDocument();
  });

  it("shows WR receiving averages in the header boxes", async () => {
    renderPage("nico-collins");
    const header = await profileHeader("Nico Collins");
    const boxes = within(header);
    expect(boxes.getByText("REC/G")).toBeInTheDocument();
    expect(boxes.getByText("YDS/G")).toBeInTheDocument();
    expect(boxes.getByText("TD/G")).toBeInTheDocument();
    expect(boxes.getByText("5.0")).toBeInTheDocument();
    expect(boxes.getByText("75.0")).toBeInTheDocument();
    expect(boxes.getByText("0.5")).toBeInTheDocument();
    expect(boxes.queryByText("YDS/G")?.textContent).toBe("YDS/G");
    expect(boxes.queryByText("RTG")).not.toBeInTheDocument();
  });

  it("hides career changes for a rookie", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        bio: { ...STROUD.bio, experience_years: 0 },
      }),
    });
    mountPage("cj-stroud");
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("225.0")).toBeInTheDocument();
    expect(boxes.getByText("This season")).toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
    expect(boxes.queryByText(/^[▲▼]/)).not.toBeInTheDocument();
  });

  it("shows career averages when the player has no season games", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        season: null,
        games: [],
      }),
    });
    mountPage("cj-stroud");
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.getByText("220.0")).toBeInTheDocument();
    expect(boxes.getByText("Career")).toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
  });

  it("hides the header boxes when season and career stats are missing", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        season: null,
        career: null,
        games: [],
        seasons: [],
        splits: [],
      }),
    });
    mountPage("cj-stroud");
    const header = await profileHeader();
    const boxes = within(header);
    expect(boxes.queryByText("YDS/G")).not.toBeInTheDocument();
    expect(boxes.queryByText("This season")).not.toBeInTheDocument();
    expect(boxes.queryByText("Career")).not.toBeInTheDocument();
    expect(boxes.queryByText("This season vs career")).not.toBeInTheDocument();
  });

  it("hides the header boxes when the position has no counting stats", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        name: "Laremy Tunsil",
        slug: "laremy-tunsil",
        position_group: "other",
        bio: { ...STROUD.bio, position: "OT", jersey: "78" },
        season: { label: "2026", gp: 16 },
        career: { gp: 80 },
        games: [],
        seasons: [],
        splits: [],
      }),
    });
    mountPage("laremy-tunsil");
    const header = await profileHeader("Laremy Tunsil");
    expect(within(header).queryByText("This season")).not.toBeInTheDocument();
    expect(within(header).queryByText("This season vs career")).not.toBeInTheDocument();
    expect(within(header).getByText("OT · #78")).toBeInTheDocument();
  });

  it("shows Player not found on 404", async () => {
    renderPage("nobody-here", "", 404);
    expect(await screen.findByText("Player not found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "← Back" })).toBeInTheDocument();
  });

  it("shows Unable to load player on other errors", async () => {
    renderPage("cj-stroud", "", 502);
    expect(await screen.findByText("Unable to load player")).toBeInTheDocument();
  });

  it("shows empty season and missing career states", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        season: null,
        career: null,
        games: [],
        seasons: [],
        splits: [],
      }),
    });
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/nfl/players/cj-stroud"]}>
          <Routes>
            <Route
              path="/nfl/players/:playerSlug"
              element={<NflPlayerProfilePage />}
            />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getAllByText("No games this season").length).toBeGreaterThan(0);
    expect(screen.getByText("Career stats unavailable")).toBeInTheDocument();
    expect(screen.queryByText("Latest Performance")).not.toBeInTheDocument();
  });

  it("shows Season stats unavailable when the position has no counting stats", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        ...STROUD,
        name: "Laremy Tunsil",
        slug: "laremy-tunsil",
        position_group: "other",
        bio: { ...STROUD.bio, position: "OT", jersey: "78" },
        season: null,
        career: null,
        games: [],
        seasons: [],
        splits: [],
      }),
    });
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/nfl/players/laremy-tunsil"]}>
          <Routes>
            <Route
              path="/nfl/players/:playerSlug"
              element={<NflPlayerProfilePage />}
            />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByRole("heading", { name: "Laremy Tunsil" })).toBeInTheDocument();
    expect(screen.getByText("Season stats unavailable")).toBeInTheDocument();
    expect(screen.getByText("Career stats unavailable")).toBeInTheDocument();
  });

  it("shows Props when the board has a matching line", async () => {
    mockProfileAndBoard([
      nflPropRow({ player_name: "C.J. Stroud", stat: "passing_yards", line: 245.5 }),
    ]);
    mountPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    const props = await screen.findByRole("heading", { name: "Props" });
    const box = props.closest("section") as HTMLElement;
    expect(within(box).queryByText("Bookmaker")).not.toBeInTheDocument();
    expect(within(box).getByRole("button", { name: "Bookmaker" })).toHaveTextContent(
      "PrizePicks",
    );
    expect(within(box).getByText("Pass Yds")).toBeInTheDocument();
    expect(within(box).getByText("245.5")).toBeInTheDocument();
  });

  it("hides Props when the player has no upcoming lines", async () => {
    mockProfileAndBoard([]);
    const client = mountPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    await waitForBoardSettled(client);
    expect(screen.queryByRole("heading", { name: "Props" })).not.toBeInTheDocument();
  });

  it("hides Props when the only matching line is from a started game", async () => {
    mockProfileAndBoard([
      nflPropRow({
        player_name: "C.J. Stroud",
        stat: "passing_yards",
        line: 245.5,
        game_start_at: "2020-01-01T00:00:00Z",
      }),
    ]);
    const client = mountPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    await waitForBoardSettled(client);
    expect(screen.queryByRole("heading", { name: "Props" })).not.toBeInTheDocument();
  });

  it("shows No lines when a later book has none", async () => {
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
            rows: draftkings
              ? []
              : [
                  nflPropRow({
                    player_name: "C.J. Stroud",
                    stat: "passing_yards",
                    line: 245.5,
                  }),
                ],
          }),
        };
      }
      return { ok: true, status: 200, json: async () => STROUD };
    });
    mountPage("cj-stroud");
    const props = await screen.findByRole("heading", { name: "Props" });
    const box = props.closest("section") as HTMLElement;
    await user.click(within(box).getByRole("button", { name: "Bookmaker" }));
    await user.click(screen.getByRole("option", { name: "DraftKings" }));
    expect(await within(box).findByText("No lines")).toBeInTheDocument();
  });

  it("keeps the profile when the props request fails", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/props/board")) {
        return { ok: false, status: 500, json: async () => ({}) };
      }
      return { ok: true, status: 200, json: async () => STROUD };
    });
    const client = mountPage("cj-stroud");
    expect(await screen.findByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getByText("Career Regular Season")).toBeInTheDocument();
    await waitForBoardSettled(client);
    expect(screen.queryByRole("heading", { name: "Props" })).not.toBeInTheDocument();
    expect(screen.queryByText("No lines")).not.toBeInTheDocument();
  });

  it("shows No lines when a later props request fails after the card appeared", async () => {
    const user = userEvent.setup();
    fetchMock.mockImplementation(async (input: RequestInfo) => {
      const url = String(input);
      if (url.includes("/props/board")) {
        if (url.includes("book=draftkings")) {
          return { ok: false, status: 500, json: async () => ({}) };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            as_of: "2099-01-01T00:00:00Z",
            warnings: [],
            rows: [
              nflPropRow({
                player_name: "C.J. Stroud",
                stat: "passing_yards",
                line: 245.5,
              }),
            ],
          }),
        };
      }
      return { ok: true, status: 200, json: async () => STROUD };
    });
    mountPage("cj-stroud");
    const props = await screen.findByRole("heading", { name: "Props" });
    const box = props.closest("section") as HTMLElement;
    await user.click(within(box).getByRole("button", { name: "Bookmaker" }));
    await user.click(screen.getByRole("option", { name: "DraftKings" }));
    expect(await within(box).findByText("No lines")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "C.J. Stroud" })).toBeInTheDocument();
  });
});

function mockProfileAndBoard(rows: ReturnType<typeof nflPropRow>[]) {
  fetchMock.mockImplementation(async (input: RequestInfo) => {
    const url = String(input);
    if (url.includes("/props/board")) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          as_of: "2099-01-01T00:00:00Z",
          warnings: [],
          rows,
        }),
      };
    }
    return { ok: true, status: 200, json: async () => STROUD };
  });
}

function nflPropRow(
  over: Partial<{
    player_name: string;
    stat: string;
    line: number;
    game_start_at: string;
  }> = {},
) {
  const line = over.line ?? 245.5;
  const playerName = over.player_name ?? "C.J. Stroud";
  return {
    player_name: playerName,
    player_key: playerName.toLowerCase(),
    headshot_url: null,
    team_abbrev: "HOU",
    opponent_abbrev: "PHI",
    home_away: "away",
    stat: over.stat ?? "passing_yards",
    market_label: `Over ${line} Passing Yards`,
    side: "over",
    line,
    game_id: "401873140",
    game_start_at: over.game_start_at ?? "2099-12-25T01:15:00Z",
    anchor: {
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
    season_avg: 248.1,
    l10_avg: null,
    l10_span_days: null,
    l10_missed: null,
  };
}
