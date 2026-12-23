import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { WnbaPregameBroadcastHeader } from "./WnbaPregameBroadcastHeader";
import { buildScheduledDetail } from "../lib/testFixtures";

const detail = buildScheduledDetail({
  broadcast: "ION",
  away: {
    id: "away1",
    abbrev: "MIN",
    name: "Minnesota Lynx",
    score: null,
    record: "22-8",
    last10: "7-3",
    color: "#236192",
    logoUrl: null,
  },
  home: {
    id: "home1",
    abbrev: "TOR",
    name: "Toronto Tempo",
    score: null,
    record: "15-14",
    last10: "4-6",
    color: "#B4975A",
    logoUrl: null,
  },
});

const tabs = [
  { id: "preview", label: "Preview" },
  { id: "away", label: "Lynx" },
  { id: "home", label: "Tempo" },
];

describe("WnbaPregameBroadcastHeader", () => {
  it("stacks nickname, record, then last 10 on both slabs", () => {
    render(
      <WnbaPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab="preview"
        onTabChange={() => {}}
      />,
    );
    const away = screen.getByTestId("wnba-pregame-slab-away");
    const home = screen.getByTestId("wnba-pregame-slab-home");
    const awayRecord = within(away).getByText("22-8");
    const awayLast = within(away).getByText(/7-3 in Last 10/);
    const awayName = within(away).getByText("Lynx");
    expect(
      awayName.compareDocumentPosition(awayRecord) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      awayRecord.compareDocumentPosition(awayLast) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(awayName).toHaveClass("font-bold");
    expect(within(home).getByText("15-14")).toBeInTheDocument();
    expect(within(home).getByText(/4-6 in Last 10/)).toBeInTheDocument();
    expect(within(home).getByText("Tempo")).toHaveClass("font-bold");
  });

  it("centers Preview Lynx Tempo tabs without Props", () => {
    render(
      <WnbaPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab="preview"
        onTabChange={() => {}}
      />,
    );
    const tablist = screen.getByRole("tablist");
    expect(tablist).toHaveClass(/justify-center/);
    expect(screen.getByRole("tab", { name: "Preview" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Lynx" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Tempo" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
  });

  it("omits record and last-10 lines when null", () => {
    const withoutForm = buildScheduledDetail({
      away: { ...detail.away, record: null, last10: null },
      home: { ...detail.home, record: null, last10: null },
    });
    render(
      <WnbaPregameBroadcastHeader
        detail={withoutForm}
        tabs={tabs}
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );
    expect(screen.queryByText(/in Last 10/i)).not.toBeInTheDocument();
    expect(screen.queryByText("22-8")).not.toBeInTheDocument();
  });

  it("puts broadcast on the left and the start time on the far right", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-07-30T20:00:00Z"));
    render(
      <WnbaPregameBroadcastHeader
        detail={detail}
        tabs={tabs}
        activeTab="preview"
        onTabChange={() => {}}
      />,
    );
    const meta = screen.getByTestId("wnba-game-header-meta");
    expect(within(meta).getByText("ION")).toBeInTheDocument();
    expect(within(meta).getByText("Today 7:00 PM")).toBeInTheDocument();
    expect(meta).toHaveClass("h-[45px]", "rounded-t-[16px]");
    expect(screen.getByTestId("wnba-game-header-banner")).toHaveClass(
      "h-[90px]",
    );
    vi.useRealTimers();
  });
});
