import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { WnbaPregameBroadcastHeader } from "./WnbaPregameBroadcastHeader";
import { buildScheduledDetail } from "../lib/testFixtures";

const detail = buildScheduledDetail({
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

describe("WnbaPregameBroadcastHeader", () => {
  it("stacks bold team name, record, then last 10 on both slabs", () => {
    render(
      <WnbaPregameBroadcastHeader
        detail={detail}
        activeTab="preview"
        onTabChange={() => {}}
      />,
    );
    const away = screen.getByTestId("wnba-pregame-slab-away");
    const home = screen.getByTestId("wnba-pregame-slab-home");
    const awayRecord = within(away).getByText("22-8");
    const awayLast = within(away).getByText(/7-3 in Last 10/);
    const awayName = within(away).getByText("Minnesota Lynx");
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
    expect(within(home).getByText("Toronto Tempo")).toHaveClass("font-bold");
  });

  it("centers Preview Away Home tabs without Props", () => {
    render(
      <WnbaPregameBroadcastHeader
        detail={detail}
        activeTab="preview"
        onTabChange={() => {}}
      />,
    );
    const tablist = screen.getByRole("tablist");
    expect(tablist).toHaveClass(/justify-center/);
    expect(screen.getByRole("tab", { name: "Preview" })).toBeInTheDocument();
    expect(
      screen.getByRole("tab", { name: "Minnesota Lynx" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("tab", { name: "Toronto Tempo" }),
    ).toBeInTheDocument();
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
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );
    expect(screen.queryByText(/in Last 10/i)).not.toBeInTheDocument();
    expect(screen.queryByText("22-8")).not.toBeInTheDocument();
  });

  it("puts Today and the start time on the far right and omits share", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-07-30T20:00:00Z"));
    render(
      <WnbaPregameBroadcastHeader
        detail={detail}
        activeTab="preview"
        onTabChange={() => {}}
      />,
    );
    const header = screen.getByTestId("wnba-pregame-broadcast-header");
    const meta = header.firstElementChild as HTMLElement;
    expect(meta).toHaveClass("justify-end");
    expect(within(meta).getByText("Today 7:00 PM")).toBeInTheDocument();
    expect(within(meta).queryByText(detail.statusLabel)).not.toBeInTheDocument();
    expect(
      within(meta).queryByRole("button", { name: "Share" }),
    ).not.toBeInTheDocument();
    vi.useRealTimers();
  });
});
