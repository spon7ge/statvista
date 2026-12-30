import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MlbPlayerProfilePage } from "./MlbPlayerProfilePage";

const HITTING_SEASON = {
  label: "2026",
  gp: 140,
  avg: 0.312,
  obp: 0.41,
  slg: 0.58,
  ops: 0.99,
  hr: 42,
  rbi: 110,
  sb: 8,
  r: 100,
  h: 160,
  ab: 513,
  bb: 90,
  so: 140,
  era: null,
  whip: null,
  ip: null,
  w: null,
  l: null,
  sv: null,
  gs: null,
  k9: null,
  bb9: null,
};

const HITTING_L10 = { ...HITTING_SEASON, gp: 10, avg: 0.34, hr: 4, rbi: 12 };
const HITTING_CAREER = { ...HITTING_SEASON, gp: 1100, avg: 0.29, hr: 350, rbi: 900 };

const JUDGE = {
  name: "Aaron Judge",
  slug: "aaron-judge",
  role: "hitting",
  team_abbrev: "NYY",
  team_name: "Yankees",
  team_color: "#0C2340",
  team_alternate_color: "#C4CED4",
  headshot_url: "https://a.espncdn.com/i/headshots/mlb/players/full/33192.png",
  bio: {
    position: "RF",
    jersey: "99",
    birth_date: "1992-04-26",
    age: 34,
    height: "6'7\"",
    weight: "282 lbs",
    experience_years: 10,
  },
  season: HITTING_SEASON,
  l10: HITTING_L10,
  career: HITTING_CAREER,
  seasons: [
    {
      ...HITTING_SEASON,
      team_abbrev: "NYY",
      advanced: { ops: 0.99, iso: 0.268, babip: 0.34, bb_pct: 15.0, k_pct: 23.3, fip: null, k9: null, bb9: null, hr9: null, whip: null },
    },
    {
      ...HITTING_SEASON,
      label: "2025",
      team_abbrev: "NYY",
      avg: 0.28,
      hr: 35,
      advanced: null,
    },
  ],
  splits: [
    {
      title: "Location",
      rows: [
        { ...HITTING_SEASON, label: "Home", avg: 0.33, hr: 24 },
        { ...HITTING_SEASON, label: "Away", avg: 0.29, hr: 18 },
      ],
    },
  ],
  games: [
    game("2026-09-20", "BOS", true, "W", 2, 1),
    game("2026-09-18", "TB", false, "L", 1, 0),
    game("2026-09-16", "TOR", true, "W", 2, 1),
    game("2026-09-14", "BAL", true, "W", 0, 0),
    game("2026-09-12", "CLE", false, "L", 1, 0),
    game("2026-09-10", "DET", true, "W", 3, 2),
  ],
  hitting: null,
  pitching: null,
};

function game(
  date: string,
  opp: string,
  home: boolean,
  wl: string,
  hits: number,
  hr: number,
) {
  return {
    date,
    home_away: home ? "home" : "away",
    opp,
    wl,
    team_score: null,
    opp_score: null,
    ab: 4,
    r: 1,
    h: hits,
    hr,
    rbi: hr + 1,
    bb: 1,
    so: 1,
    sb: 0,
    avg: hits / 4,
    ip: null,
    er: null,
    era: null,
    whip: null,
    pitches: null,
    decision: null,
  };
}

const COLE = {
  ...JUDGE,
  name: "Gerrit Cole",
  slug: "gerrit-cole",
  role: "pitching",
  bio: { ...JUDGE.bio, position: "P", jersey: "45" },
  season: {
    ...HITTING_SEASON,
    avg: null,
    hr: null,
    rbi: null,
    era: 2.5,
    whip: 1.0,
    so: 200,
    ip: "180.0",
    w: 14,
    l: 6,
  },
  l10: {
    ...HITTING_SEASON,
    gp: 10,
    era: 2.2,
    whip: 0.95,
    so: 70,
    ip: "62.0",
  },
  career: {
    ...HITTING_CAREER,
    era: 3.2,
    whip: 1.1,
    so: 2000,
    ip: "1800.0",
  },
  seasons: [
    {
      ...HITTING_SEASON,
      team_abbrev: "NYY",
      era: 2.5,
      whip: 1.0,
      so: 200,
      ip: "180.0",
      advanced: { ops: null, iso: null, babip: null, bb_pct: null, k_pct: null, fip: 3.1, k9: 10, bb9: 2, hr9: 0.8, whip: 1.0 },
    },
  ],
  splits: [
    {
      title: "Location",
      rows: [
        { ...HITTING_SEASON, label: "Home", era: 2.2, whip: 0.9, so: 110 },
        { ...HITTING_SEASON, label: "Away", era: 2.8, whip: 1.1, so: 90 },
      ],
    },
  ],
  games: [
    {
      date: "2026-09-19",
      home_away: "home",
      opp: "BOS",
      wl: "W",
      team_score: null,
      opp_score: null,
      ab: null,
      r: null,
      h: 4,
      hr: 0,
      rbi: null,
      bb: 1,
      so: 10,
      sb: null,
      avg: null,
      ip: "7.0",
      er: 1,
      era: 1.29,
      whip: 0.71,
      pitches: 98,
      decision: "W",
    },
  ],
};

function renderProfile(slug = "aaron-judge", search = "") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/mlb/players/${slug}${search}`]}>
        <Routes>
          <Route
            path="/mlb/players/:playerSlug"
            element={<MlbPlayerProfilePage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("MlbPlayerProfilePage", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows overview last 5 games and header hitting stats", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => JUDGE });
    renderProfile();
    expect(await screen.findByRole("heading", { name: "Aaron Judge" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Overview" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Recents" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Stats" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Splits" })).toBeInTheDocument();
    const header = screen.getByRole("heading", { name: "Aaron Judge" }).closest("header");
    expect(header).not.toBeNull();
    expect(within(header as HTMLElement).getByText("AVG")).toBeInTheDocument();
    expect(within(header as HTMLElement).getByText("HR")).toBeInTheDocument();
    expect(within(header as HTMLElement).getByText("RBI")).toBeInTheDocument();
    expect(within(header as HTMLElement).getByText("This season vs career")).toBeInTheDocument();
    expect(
      within(header as HTMLElement).getByLabelText(
        ".312 batting average, up .022 from career",
      ),
    ).toBeInTheDocument();
    expect(within(header as HTMLElement).getByText("350")).toBeInTheDocument();
    expect(within(header as HTMLElement).getByText("900")).toBeInTheDocument();
    expect(within(header as HTMLElement).queryByText("308.0")).not.toBeInTheDocument();
    expect(screen.getByText("Yankees")).toBeInTheDocument();
    expect(screen.getByText("RF · #99")).toBeInTheDocument();
    expect(screen.getByText("2026 Regular Season")).toBeInTheDocument();
    expect(screen.getByText("Career Regular Season")).toBeInTheDocument();
    const lastFive = screen.getByRole("heading", { name: "Last 5 Games" }).closest("section");
    expect(lastFive).not.toBeNull();
    expect(within(lastFive as HTMLElement).getByText("BOS")).toBeInTheDocument();
    expect(within(lastFive as HTMLElement).getByText("CLE")).toBeInTheDocument();
    expect(within(lastFive as HTMLElement).queryByText("DET")).not.toBeInTheDocument();
  });

  it("shows Regular Season and L10 plus every game on Recents", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => JUDGE });
    renderProfile();
    await screen.findByRole("heading", { name: "Aaron Judge" });
    await user.click(screen.getByRole("tab", { name: "Recents" }));
    const averages = screen.getByRole("table", { name: "Season and L10 averages" });
    const averageRows = within(averages).getAllByRole("row");
    expect(averageRows).toHaveLength(3);
    expect(within(averageRows[1]).getByRole("rowheader")).toHaveTextContent("Regular Season");
    expect(within(averageRows[2]).getByRole("rowheader")).toHaveTextContent("L10");
    const logs = screen.getByRole("heading", { name: "Game Logs" }).closest("section");
    const table = within(logs as HTMLElement).getByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(7);
    expect(within(table).getByText("Thu, Sep 10")).toBeInTheDocument();
  });

  it("opens Recents from the query string", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => JUDGE });
    renderProfile("aaron-judge", "?tab=recents");
    expect(await screen.findByRole("heading", { name: "Aaron Judge" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Recents" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("rowheader", { name: "L10" })).toBeInTheDocument();
  });

  it("shows season lines and advanced stats on the Stats tab", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => JUDGE });
    renderProfile();
    await screen.findByRole("heading", { name: "Aaron Judge" });
    await user.click(screen.getByRole("tab", { name: "Stats" }));
    expect(screen.getByText("2026")).toBeInTheDocument();
    expect(screen.getByText("2025")).toBeInTheDocument();
    const advanced = screen.getByRole("button", { name: "Advanced" });
    advanced.focus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("columnheader", { name: "OPS" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "ISO" })).toBeInTheDocument();
  });

  it("shows split tables on the Splits tab", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => JUDGE });
    renderProfile();
    await screen.findByRole("heading", { name: "Aaron Judge" });
    await user.click(screen.getByRole("tab", { name: "Splits" }));
    expect(screen.getByRole("heading", { name: "Location" })).toBeInTheDocument();
    expect(screen.getByText("Home")).toBeInTheDocument();
    expect(screen.getByText("Away")).toBeInTheDocument();
  });

  it("uses pitching header stats for a pitcher", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => COLE });
    renderProfile("gerrit-cole");
    const heading = await screen.findByRole("heading", { name: "Gerrit Cole" });
    const header = heading.closest("header") as HTMLElement;
    expect(within(header).getByText("ERA")).toBeInTheDocument();
    expect(within(header).getByText("WHIP")).toBeInTheDocument();
    expect(within(header).getByText("SO")).toBeInTheDocument();
    expect(within(header).queryByText("AVG")).not.toBeInTheDocument();
    expect(
      within(header).getByLabelText(
        "2.50 earned run average, down 0.70 from career",
      ),
    ).toBeInTheDocument();
    expect(within(header).getByText("2000")).toBeInTheDocument();
    expect(within(header).queryByText("1800.0")).not.toBeInTheDocument();
  });

  it("shows Player not found on 404", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 404, json: async () => ({}) });
    renderProfile("nobody-here");
    expect(await screen.findByText("Player not found")).toBeInTheDocument();
  });
});
