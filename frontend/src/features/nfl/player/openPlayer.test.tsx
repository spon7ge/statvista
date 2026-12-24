import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { NbaPropPicksTable } from "@/features/nba/league/NbaPropPicksTable";
import {
  NflOpenPlayerProvider,
  NflPlayerNameButton,
  NflPlayerNameText,
} from "./openPlayer";

describe("NFL player links", () => {
  it("links a box-score name to the NFL profile", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflPlayerNameButton name="C.J. Stroud" />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "C.J. Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
  });

  it("links a last-name card using the full name slug", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflPlayerNameText name="Stroud" fullName="C.J. Stroud" />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
  });

  it("leaves names unlinked without the NFL provider", () => {
    render(
      <MemoryRouter>
        <NflPlayerNameButton name="C.J. Stroud" />
        <NflPlayerNameText name="Stroud" fullName="C.J. Stroud" />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("link", { name: "C.J. Stroud" })).toBeNull();
    expect(screen.getByRole("button", { name: "C.J. Stroud" })).toBeInTheDocument();
    expect(screen.getByText("Stroud")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Stroud" })).toBeNull();
  });

  it("keeps a name that slugs to empty as plain text", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflPlayerNameButton name="..." />
          <NflPlayerNameText name="???" />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.queryByRole("link", { name: "..." })).toBeNull();
    expect(screen.getByRole("button", { name: "..." })).toBeInTheDocument();
    expect(screen.getByText("???")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "???" })).toBeNull();
  });

  it("matches NBA hover and keyboard focus on name links", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflPlayerNameButton name="C.J. Stroud" />
          <NflPlayerNameText name="Stroud" fullName="C.J. Stroud" />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    const buttonLink = screen.getByRole("link", { name: "C.J. Stroud" });
    const textLink = screen.getByRole("link", { name: "Stroud" });
    for (const link of [buttonLink, textLink]) {
      expect(link.className).toContain("hover:text-c4");
      expect(link.className).toContain("focus-visible:outline");
      expect(link.className).toContain("focus-visible:outline-2");
      expect(link.className).toContain("focus-visible:outline-offset-2");
      expect(link.className).toContain("focus-visible:outline-c4");
    }
  });

  it("links shared props-board names to the NFL profile when the NFL provider is present", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NbaPropPicksTable
            rows={[
              {
                player_name: "C.J. Stroud",
                headshot_url: null,
                team_abbrev: "HOU",
                opponent_abbrev: "PHI",
                home_away: "away",
                stat: "passing_yards",
                market_label: "Over 249.5 Passing Yards",
                side: "over",
                line: 249.5,
                game_id: "401873140",
                game_start_at: "2099-12-25T01:15:00Z",
                anchor: {
                  book: "prizepicks",
                  american: -137,
                  url: null,
                  line: 249.5,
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
              },
            ]}
          />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "C.J. Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
  });
});
