import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { buildScheduledDetail } from "../lib/testFixtures";
import { NbaPregameBroadcastHeader } from "./NbaPregameBroadcastHeader";

const detail = buildScheduledDetail({
  league: "nba",
  broadcast: "NBC/Peacock",
  away: {
    id: "okc",
    abbrev: "OKC",
    name: "Oklahoma City Thunder",
    score: null,
    record: "15-16",
    last10: "4-6",
    color: "#007AC1",
    logoUrl: "https://example.com/okc.png",
  },
  home: {
    id: "cha",
    abbrev: "CHA",
    name: "Charlotte Hornets",
    score: null,
    record: "9-20",
    last10: "4-6",
    color: "#1D1160",
    logoUrl: "https://example.com/cha.png",
  },
});

const tabs = [
  { id: "preview", label: "Preview" },
  { id: "away", label: "Thunder" },
  { id: "home", label: "Hornets" },
];

function renderHeader(
  overrides: Partial<typeof detail> = {},
  activeTab = "preview",
  onTabChange = vi.fn(),
) {
  return render(
    <NbaPregameBroadcastHeader
      detail={{ ...detail, ...overrides }}
      tabs={tabs}
      activeTab={activeTab}
      onTabChange={onTabChange}
    />,
  );
}

describe("NbaPregameBroadcastHeader", () => {
  it("lets each logo nearly fill its side and pulls team name, record, and last 10 to the middle", () => {
    renderHeader();

    const awayLogo = screen.getByTestId("nba-pregame-logo-away");
    const homeLogo = screen.getByTestId("nba-pregame-logo-home");
    expect(awayLogo).toHaveClass("sm:left-0");
    expect(awayLogo).not.toHaveClass("sm:right-0");
    expect(homeLogo).toHaveClass("sm:right-0");
    expect(homeLogo).not.toHaveClass("sm:left-0");
    expect(awayLogo.querySelector("img")).toHaveClass("h-[90px]");
    expect(homeLogo.querySelector("img")).toHaveClass("h-[90px]");

    const away = screen.getByTestId("nba-pregame-slab-away");
    const home = screen.getByTestId("nba-pregame-slab-home");
    expect(away).toHaveClass("sm:justify-end");
    expect(home).toHaveClass("sm:justify-start");
    expect(within(away).getByText("Thunder")).toBeInTheDocument();
    expect(within(away).queryByText(/Oklahoma/)).not.toBeInTheDocument();
    expect(within(home).getByText("Hornets")).toBeInTheDocument();
    expect(within(home).queryByText(/Charlotte/)).not.toBeInTheDocument();

    const awayRecord = within(away).getByText("15-16");
    const awayName = within(away).getByText("Thunder");
    const awayLast = within(away).getByText("4-6 in Last 10");
    expect(
      awayName.compareDocumentPosition(awayRecord) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      awayRecord.compareDocumentPosition(awayLast) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(awayName).toHaveClass("font-bold");
    expect(within(home).getByText("Hornets")).toHaveClass("font-bold");

    expect(away.querySelector("[data-testid=nba-pregame-meta-away]")).toHaveClass(
      "sm:items-end",
    );
    expect(home.querySelector("[data-testid=nba-pregame-meta-home]")).toHaveClass(
      "sm:items-start",
    );
  });

  it("paints slabs with the raw team colors used in the stats below", () => {
    const spursAtBulls = buildScheduledDetail({
      league: "nba",
      away: {
        id: "sas",
        abbrev: "SAS",
        name: "San Antonio Spurs",
        score: null,
        record: "12-10",
        last10: "6-4",
        color: "#C4CED4",
        logoUrl: null,
      },
      home: {
        id: "chi",
        abbrev: "CHI",
        name: "Chicago Bulls",
        score: null,
        record: "11-11",
        last10: "5-5",
        color: "#CE1141",
        logoUrl: null,
      },
    });
    render(
      <NbaPregameBroadcastHeader
        detail={spursAtBulls}
        tabs={[
          { id: "preview", label: "Preview" },
          { id: "away", label: "Spurs" },
          { id: "home", label: "Bulls" },
        ]}
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );

    const away = screen.getByTestId("nba-pregame-slab-away");
    const home = screen.getByTestId("nba-pregame-slab-home");
    expect(away).toHaveStyle({ backgroundColor: "rgb(196, 206, 212)" });
    expect(home).toHaveStyle({ backgroundColor: "rgb(206, 17, 65)" });
    expect(away.querySelector("[class*='bg-black']")).toBeNull();
    expect(home.querySelector("[class*='bg-black']")).toBeNull();
    expect(within(away).getByText("Spurs")).toHaveClass("text-c1");
    expect(within(home).getByText("Bulls")).toHaveClass("text-c3");
  });

  it("puts the Game Info broadcast on the left and the tip time on the right", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-12-21T20:00:00Z"));
    const tonight = buildScheduledDetail({
      league: "nba",
      broadcast: "NBC/Peacock",
      statusLabel: "12/21 - 7:00 PM EST",
      gameDate: "2026-12-22",
    });

    render(
      <NbaPregameBroadcastHeader
        detail={tonight}
        tabs={tabs}
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );

    const meta = screen.getByTestId("nba-game-header-meta");
    expect(meta).toHaveClass("h-[45px]", "bg-c2", "rounded-t-[16px]");
    expect(within(meta).getByText("NBC/Peacock")).toBeInTheDocument();
    expect(within(meta).getByText("Today 7:00 PM")).toBeInTheDocument();
    expect(screen.queryByText("12/21 - 7:00 PM EST")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Share" })).not.toBeInTheDocument();

    vi.useRealTimers();
  });

  it("omits the top-left broadcast when Game Info has none", () => {
    renderHeader({ broadcast: null });

    const meta = screen.getByTestId("nba-game-header-meta");
    expect(within(meta).queryByText("NBC/Peacock")).not.toBeInTheDocument();
    expect(meta.textContent?.trim()).not.toBe("");
  });

  it("renders Preview and nickname tabs on the same grey as the boxes below", async () => {
    const user = userEvent.setup();
    const onTabChange = vi.fn();
    renderHeader({}, "preview", onTabChange);

    const tabs = screen.getByTestId("nba-game-header-tabs");
    const tablist = screen.getByRole("tablist", { name: "Game details" });
    expect(tabs).toHaveClass("bg-c2", "rounded-b-[16px]");
    expect(tablist).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Preview" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("tab", { name: "Thunder" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Hornets" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Predictions" })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Notes" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Thunder" }));
    expect(onTabChange).toHaveBeenCalledWith("away");
  });
});
