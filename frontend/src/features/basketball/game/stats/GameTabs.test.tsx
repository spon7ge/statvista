import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { buildGameDetailFixture, buildScheduledDetail } from "../../lib/testFixtures";
import { GameTabs, useGameTab } from "./GameTabs";

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="location">{location.search}</div>;
}

function Harness({
  detail,
}: {
  detail: ReturnType<typeof buildGameDetailFixture>;
}) {
  const { tabs, active, select } = useGameTab(detail.status, {
    away: detail.away.name,
    home: detail.home.name,
  });
  return (
    <>
      <GameTabs tabs={tabs} active={active} onSelect={select} idPrefix="nba-">
        {(tab) => <div data-testid="active-tab">{tab}</div>}
      </GameTabs>
      <LocationProbe />
    </>
  );
}

function renderAt(path: string, detail: ReturnType<typeof buildGameDetailFixture>) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Harness detail={detail} />
    </MemoryRouter>,
  );
}

describe("GameTabs", () => {
  it("opens Preview for a scheduled game and hides Props", () => {
    const detail = buildScheduledDetail({ league: "nba" });
    renderAt("/nba/games/1", detail);
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.queryByRole("tab", { name: "Players" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
    expect(screen.getByRole("tab", { name: detail.away.name })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: detail.home.name })).toBeInTheDocument();
    expect(screen.getByTestId("active-tab")).toHaveTextContent("preview");
  });

  it("opens Summary for a live game", () => {
    renderAt("/nba/games/1", buildGameDetailFixture({ league: "nba", status: "live" }));
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Boxscore" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Players" })).not.toBeInTheDocument();
  });

  it("opens Summary first for a final game", () => {
    renderAt("/nba/games/1", buildGameDetailFixture({ league: "nba", status: "final" }));
    expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Boxscore" })).toBeInTheDocument();
    expect(screen.getByTestId("active-tab")).toHaveTextContent("summary");
  });

  it("reads and writes the tab query", async () => {
    const user = userEvent.setup();
    renderAt(
      "/nba/games/1?tab=boxscore",
      buildGameDetailFixture({ league: "nba", status: "live" }),
    );
    expect(screen.getByTestId("active-tab")).toHaveTextContent("boxscore");
    await user.click(screen.getByRole("tab", { name: "Summary" }));
    expect(screen.getByTestId("location").textContent).toContain("tab=summary");
    expect(screen.getByTestId("active-tab")).toHaveTextContent("summary");
  });
});
