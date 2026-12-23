import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { neonGlowColor } from "@/shared/lib/neonGlowColor";
import { WinProbabilityPanel } from "./WinProbabilityPanel";
import { buildGameDetailFixture } from "../lib/testFixtures";
import type {
  GameDetailWinProbability,
  GameDetailWinProbabilityPoint,
} from "../lib/types";

function buildDenseTimeline(count: number): GameDetailWinProbabilityPoint[] {
  return Array.from({ length: count }, (_, index) => ({
    id: `wp-${index}`,
    period: 1,
    clock: `${Math.max(0, 10 - Math.floor(index / 40))}:${String(index % 60).padStart(2, "0")}`,
    awayScore: index,
    homeScore: Math.max(0, index - 1),
    awayWinPct: 50,
    homeWinPct: 50,
    teamId: "home1",
  }));
}

describe("WinProbabilityPanel", () => {
  it("renders a mirrored live chart with a team rail and no nested stats", () => {
    render(<WinProbabilityPanel detail={buildGameDetailFixture()} />);

    expect(screen.getByTestId("wnba-game-flow")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /win probability/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /win probability/i }),
    ).not.toHaveClass("sr-only");
    expect(screen.queryByText("Game flow")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Win probability chart")).toBeInTheDocument();
    expect(screen.getAllByText("100%")).toHaveLength(2);
    expect(screen.getAllByText("75%")).toHaveLength(2);
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("Q2")).toBeInTheDocument();
    expect(screen.getByText("Q3")).toBeInTheDocument();
    expect(screen.getByText("Q4")).toBeInTheDocument();
    expect(screen.getByTestId("wp-live-status")).toHaveTextContent("Live");
    expect(screen.getByTestId("wp-live-away-pct")).toHaveTextContent("46%");
    expect(screen.getByTestId("wp-live-home-pct")).toHaveTextContent("54%");
    expect(screen.getByText("GS")).toBeInTheDocument();
    expect(screen.getByText("PHX")).toBeInTheDocument();
    expect(screen.queryByRole("img", { name: /valkyries/i })).not.toBeInTheDocument();
    expect(screen.getByTestId("wp-unplayed")).toBeInTheDocument();
  });

  it("shows team logos on the live win probability rail when logo urls are set", () => {
    render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({
          away: {
            id: "away1",
            abbrev: "GS",
            name: "Golden State Valkyries",
            score: 10,
            record: null,
            last10: null,
            color: "#37004D",
            logoUrl: "https://example.com/gs.png",
          },
          home: {
            id: "home1",
            abbrev: "PHX",
            name: "Phoenix Mercury",
            score: 9,
            record: null,
            last10: null,
            color: "#201747",
            logoUrl: "https://example.com/phx.png",
          },
        })}
      />,
    );

    expect(screen.getByRole("img", { name: "Golden State Valkyries" })).toHaveAttribute(
      "src",
      "https://example.com/gs.png",
    );
    expect(screen.getByRole("img", { name: "Phoenix Mercury" })).toHaveAttribute(
      "src",
      "https://example.com/phx.png",
    );
    expect(screen.queryByText("GS")).not.toBeInTheDocument();
    expect(screen.queryByText("PHX")).not.toBeInTheDocument();
    expect(screen.queryByText("Team stats")).not.toBeInTheDocument();
    expect(screen.queryByText("Field goal %")).not.toBeInTheDocument();
  });

  it("keeps the latest point on the rail instead of dual on-chart labels", () => {
    render(<WinProbabilityPanel detail={buildGameDetailFixture()} />);

    expect(screen.queryByText(/Above the midline favors/)).not.toBeInTheDocument();
    expect(screen.queryByText("GS 10–8 PHX")).not.toBeInTheDocument();
    expect(screen.queryByTestId("wnba-game-flow-home-pct")).not.toBeInTheDocument();
    expect(screen.getByTestId("wp-live-home-pct")).toHaveTextContent("54%");
    expect(screen.getByTestId("wp-live-away-pct")).toHaveTextContent("46%");
    expect(screen.getByTestId("wp-live-status")).toHaveTextContent("Live");
  });

  it("keeps home and away % labels vertically separated when win pcts are close", () => {
    const winProbability: GameDetailWinProbability = {
      summary: null,
      timeline: [
        {
          id: "wp-close",
          period: 2,
          clock: "5:00",
          awayScore: 40,
          homeScore: 41,
          awayWinPct: 49,
          homeWinPct: 51,
          teamId: "home1",
        },
      ],
      teamStats: [],
    };

    render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({
          status: "scheduled",
          statusLabel: "7:00 PM ET",
          winProbability,
        })}
      />,
    );

    const home = screen.getByTestId("wnba-game-flow-home-pct");
    const away = screen.getByTestId("wnba-game-flow-away-pct");
    const homeY = Number(home.getAttribute("y"));
    const awayY = Number(away.getAttribute("y"));
    expect(Math.abs(homeY - awayY)).toBeGreaterThanOrEqual(22);
  });

  it("updates on-chart labels when pointer moves near an earlier timeline point", () => {
    const { container } = render(
      <WinProbabilityPanel detail={buildGameDetailFixture()} />,
    );
    const chart = container.querySelector("svg");
    expect(chart).not.toBeNull();
    chart!.getBoundingClientRect = () =>
      ({
        left: 0,
        top: 0,
        width: 640,
        height: 112,
        right: 640,
        bottom: 112,
        x: 0,
        y: 0,
        toJSON: () => ({}),
      }) as DOMRect;

    fireEvent.mouseMove(chart!, { clientX: 40, clientY: 110 });

    expect(screen.getByTestId("wp-live-home-pct")).toHaveTextContent("44%");
    expect(screen.getByTestId("wp-live-away-pct")).toHaveTextContent("56%");
    expect(screen.getByTestId("wp-live-status")).toHaveTextContent("Q1 8:00");
    expect(screen.getByTestId("wp-live-status")).not.toHaveTextContent(/^Live$/);
  });

  it("lets keyboard users step away from the latest point via a single slider", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <WinProbabilityPanel detail={buildGameDetailFixture()} />,
    );

    const slider = screen.getByRole("slider", {
      name: /win probability timeline/i,
    });
    await user.tab();
    expect(slider).toHaveFocus();

    fireEvent.change(slider, { target: { value: "0" } });

    expect(screen.getByTestId("wp-live-home-pct")).toHaveTextContent("44%");
    expect(screen.getByTestId("wp-live-away-pct")).toHaveTextContent("56%");
    expect(screen.getByTestId("wp-live-status")).toHaveTextContent("Q1 8:00");
    expect(screen.queryByText("GS 2–0 PHX")).not.toBeInTheDocument();
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("renders muted future path segments when a scheduled chart is scrubbed", () => {
    const { container } = render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({
          status: "scheduled",
          statusLabel: "7:00 PM ET",
        })}
      />,
    );
    const slider = screen.getByRole("slider", {
      name: /win probability timeline/i,
    });
    fireEvent.change(slider, { target: { value: "0" } });

    const muted = container.querySelectorAll("[data-wp-segment='muted']");
    expect(muted.length).toBeGreaterThanOrEqual(2);
    muted.forEach((el) => {
      expect(el.getAttribute("data-wp-segment")).toBe("muted");
    });
  });

  it("does not create a focusable marker for every dense timeline point", () => {
    const winProbability: GameDetailWinProbability = {
      summary: null,
      timeline: buildDenseTimeline(400),
      teamStats: [],
    };

    render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({ winProbability })}
      />,
    );

    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.getAllByRole("slider")).toHaveLength(1);
  });

  it("renders timeline-only data without team stats", () => {
    const winProbability: GameDetailWinProbability = {
      summary: null,
      timeline: [
        {
          id: "wp-1",
          period: 1,
          clock: "8:00",
          awayScore: 2,
          homeScore: 0,
          awayWinPct: 56,
          homeWinPct: 44,
          teamId: "away1",
        },
      ],
      teamStats: [],
    };

    render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({ winProbability })}
      />,
    );

    expect(screen.getByTestId("wp-live-home-pct")).toHaveTextContent("44%");
    expect(screen.getByTestId("wp-live-away-pct")).toHaveTextContent("56%");
    expect(screen.getByText("PHX")).toBeInTheDocument();
    expect(screen.getByText("GS")).toBeInTheDocument();
    expect(
      screen.getByRole("slider", { name: /win probability timeline/i }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Field goal %")).not.toBeInTheDocument();
  });

  it("shows an unavailable message when win probability data is missing", () => {
    render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({ winProbability: null })}
      />,
    );

    expect(screen.getByText("Win probability unavailable")).toBeInTheDocument();
  });

  it("shows unavailable when timeline is empty even if teamStats exist", () => {
    render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({
          winProbability: {
            ...buildGameDetailFixture().winProbability!,
            timeline: [],
          },
        })}
      />,
    );

    expect(screen.getByText("Game flow")).toBeInTheDocument();
    expect(screen.getByText("Win probability unavailable")).toBeInTheDocument();
    expect(
      screen.queryByLabelText("Win probability chart"),
    ).not.toBeInTheDocument();
    expect(screen.queryByText("Field goal %")).not.toBeInTheDocument();
  });

  it("wraps the live chart in the quiet GameSection surface", () => {
    render(<WinProbabilityPanel detail={buildGameDetailFixture()} />);
    const heading = screen.getByRole("heading", { name: /win probability/i });
    expect(heading.closest("section")).toHaveClass(
      "game-section",
      "bg-c2",
      "nba-board",
      "!px-[13px]",
      "!py-[9px]",
    );
  });

  it("fills the live chart with team color instead of neon lines", () => {
    const { container } = render(
      <WinProbabilityPanel detail={buildGameDetailFixture({ status: "live" })} />,
    );

    expect(container.querySelectorAll("[data-wp-segment='neon']")).toHaveLength(0);
    const away = container.querySelector("[data-wp-fill='away']");
    const home = container.querySelector("[data-wp-fill='home']");
    expect(away?.getAttribute("fill")).toBe(neonGlowColor("#37004D"));
    expect(home?.getAttribute("fill")).toBe(neonGlowColor("#201747"));
    expect(away?.getAttribute("fill-opacity")).toBe("0.62");
  });

  it("labels a finished chart Final and leaves no unplayed shade", () => {
    const { container } = render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({ status: "final", statusLabel: "Final" })}
      />,
    );

    expect(screen.getByTestId("wp-live-status")).toHaveTextContent("Final");
    expect(screen.queryByTestId("wp-unplayed")).not.toBeInTheDocument();
    expect(container.querySelector("[data-wp-fill='home']")).not.toBeNull();
    expect(container.querySelectorAll("[data-wp-segment='neon']")).toHaveLength(0);
  });

  it("uses the mirrored chart at halftime without neon", () => {
    const { container } = render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({
          status: "halftime",
          statusLabel: "Halftime",
        })}
      />,
    );

    expect(container.querySelectorAll("[data-wp-segment='neon']")).toHaveLength(0);
    expect(screen.getByTestId("wp-live-status")).toHaveTextContent("Halftime");
    expect(container.querySelector("[data-wp-fill='home']")).not.toBeNull();
  });

  it("does not neon the team lines when the game is scheduled", () => {
    const { container } = render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({ status: "scheduled" })}
      />,
    );

    expect(container.querySelectorAll("[data-wp-segment='neon']")).toHaveLength(0);
  });

  it("does not neon muted future path segments", () => {
    const { container } = render(
      <WinProbabilityPanel
        detail={buildGameDetailFixture({
          status: "scheduled",
          statusLabel: "7:00 PM ET",
        })}
      />,
    );
    fireEvent.change(
      screen.getByRole("slider", { name: /win probability timeline/i }),
      { target: { value: "0" } },
    );

    const muted = container.querySelectorAll("[data-wp-segment='muted']");
    expect(muted.length).toBeGreaterThanOrEqual(2);
    muted.forEach((el) => {
      expect(el.getAttribute("data-wp-segment")).toBe("muted");
      expect(el.getAttribute("filter")).toBeNull();
    });
  });
});
