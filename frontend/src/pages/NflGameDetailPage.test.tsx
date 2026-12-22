import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { NflGameDetailPage } from "./NflGameDetailPage";

function apiPayload() {
  return {
    espn_event_id: "401873139",
    league: "nfl",
    status: "live",
    status_label: "Q3 7:40",
    game_date: "2026-12-22",
    venue: "Arrowhead Stadium",
    venue_city: "Kansas City",
    venue_state: "MO",
    broadcast: "ESPN / ABC",
    officials: [{ name: "Shawn Smith", order: 5, position: "Referee" }],
    away: {
      id: "17",
      abbrev: "NE",
      name: "New England Patriots",
      score: 13,
      color: "#002a5c",
      logo_url: null,
      record: "7-6",
    },
    home: {
      id: "12",
      abbrev: "KC",
      name: "Kansas City Chiefs",
      score: 14,
      color: "#e31837",
      logo_url: null,
      record: "9-4",
    },
    line_score: { periods: ["1", "2", "3"], away: [7, 6, 0], home: [7, 7, 0] },
    situation: {
      possession_team_id: "12",
      down: 2,
      distance: 7,
      yard_line: 87,
      yards_to_endzone: 13,
      down_distance_text: "2nd & 7 at NE 13",
      possession_text: "NE 13",
      last_play_text: "K.Walker up the middle to NE 13 for 3 yards (G.Jacas).",
    },
    last_play_text: "K.Walker up the middle to NE 13 for 3 yards (G.Jacas).",
    scoring_plays: [],
    drives: [],
    win_probability: null,
    box_score: null,
    team_stats: [],
    fetched_at: "",
  };
}

function renderGameDetail(espnEventId: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/nfl/games/${espnEventId}`]}>
        <Routes>
          <Route path="/nfl/games/:espnEventId" element={<NflGameDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("NflGameDetailPage", () => {
  const fetchMock = vi.fn();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renders the NFL live header and Summary/Boxscore tabs", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => apiPayload(),
    });

    renderGameDetail("401873139");

    expect(await screen.findByTestId("nfl-live-center")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-broadcast-header")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Boxscore" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "← Back" })).toHaveAttribute(
      "href",
      "/nfl/matchups",
    );
  });

  it("shows unable to load when the game request fails", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 502 });

    renderGameDetail("401873139");

    expect(await screen.findByText("Unable to load game")).toBeInTheDocument();
  });
});
