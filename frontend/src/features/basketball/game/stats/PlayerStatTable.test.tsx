import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { GamePlayer } from "./gamePlayers";
import { PlayerStatTable } from "./PlayerStatTable";

const luka: GamePlayer = {
  player_key: "luka doncic",
  espn_athlete_id: "1",
  name: "Luka Doncic",
  jersey: "77",
  position: "G",
  headshot_url: null,
  injury_status: null,
  season: {
    gp: 10,
    min: 36,
    pts: 30,
    reb: 8,
    ast: 9,
    stl: 1,
    blk: 0,
    tov: 3,
    fg_pct: 50,
    fg3m: 3,
    fg3_pct: 38,
    ft_pct: 80,
    pra: 47,
  },
  l5: null,
  l10: {
    gp: 10,
    min: 36,
    pts: 36,
    reb: 8,
    ast: 9,
    stl: 1,
    blk: 0,
    tov: 3,
    fg_pct: 50,
    fg3m: 4,
    fg3_pct: 40,
    ft_pct: 80,
    pra: 53,
  },
  advanced: { usg_pct: "35.0" },
  last_game: null,
};

describe("PlayerStatTable", () => {
  it("shows average, form, and advanced groups with a sticky name", () => {
    render(<PlayerStatTable players={[luka]} />);
    expect(screen.getByRole("columnheader", { name: "PTS" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "L10 PRA" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "USG%" })).toBeInTheDocument();
    expect(screen.getByText("36 ▲")).toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: "Luka Doncic" })).toHaveClass("sticky");
  });
});
