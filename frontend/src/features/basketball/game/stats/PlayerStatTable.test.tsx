import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
  it("shows basic season stats and hides L10 and advanced columns", () => {
    render(<PlayerStatTable players={[luka]} />);

    expect(screen.getByRole("columnheader", { name: "PTS" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "FG%" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "FT%" })).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: /L10/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "USG%" })).not.toBeInTheDocument();
    expect(screen.queryByText("36 ▲")).not.toBeInTheDocument();
    expect(screen.getByRole("rowheader", { name: "Luka Doncic" })).toHaveClass("sticky");
    expect(screen.getByText("30")).toBeInTheDocument();
  });

  it("switches to advanced stats from the same pill control", async () => {
    const user = userEvent.setup();
    render(<PlayerStatTable players={[luka]} />);

    const group = screen.getByRole("group", { name: "Stat view" });
    expect(group).toHaveClass("rounded-full", "bg-c2", "p-1");
    const basic = screen.getByRole("button", { name: "Basic" });
    const advanced = screen.getByRole("button", { name: "Advanced" });
    expect(basic).toHaveAttribute("aria-pressed", "true");
    expect(basic).toHaveClass("rounded-full", "bg-[var(--white)]", "text-c1");
    expect(advanced).toHaveClass("rounded-full", "text-c3");

    await user.click(advanced);

    expect(advanced).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("columnheader", { name: "USG%" })).toBeInTheDocument();
    expect(screen.getByText("35.0")).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "PTS" })).not.toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: /L10/ })).not.toBeInTheDocument();

    await user.click(basic);
    expect(screen.getByRole("columnheader", { name: "PTS" })).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "USG%" })).not.toBeInTheDocument();
  });
});
