import { describe, expect, it, vi } from "vitest";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MlbPregameBroadcastHeader } from "./MlbPregameBroadcastHeader";
import { mlbScheduledDetail } from "../lib/testFixtures";

describe("MlbPregameBroadcastHeader", () => {
  it("renders start time, records, and last-10", () => {
    render(
      <MlbPregameBroadcastHeader
        detail={mlbScheduledDetail}
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );
    expect(screen.getByTestId("mlb-game-header-banner")).toBeInTheDocument();
    expect(screen.getByText("Today 3:40 PM")).toBeInTheDocument();
    const tablist = screen.getByRole("tablist");
    expect(
      screen.getByTestId("mlb-pregame-slab-away"),
    ).toHaveTextContent("Washington Nationals");
    expect(
      screen.getByTestId("mlb-pregame-slab-home"),
    ).toHaveTextContent("Philadelphia Phillies");
    expect(
      screen.getByRole("tab", { name: "Washington Nationals" }),
    ).toHaveTextContent("Washington Nationals");
    expect(
      screen.getByRole("tab", { name: "Philadelphia Phillies" }),
    ).toHaveTextContent("Philadelphia Phillies");
    expect(tablist).toHaveTextContent("Washington Nationals");
    expect(tablist).toHaveTextContent("Philadelphia Phillies");
    const away = screen.getByTestId("mlb-pregame-slab-away");
    const home = screen.getByTestId("mlb-pregame-slab-home");
    const awayRecord = within(away).getByText("55-59");
    const awayLast = within(away).getByText("0-5 in Last 10");
    const awayName = within(away).getByText("Washington Nationals");
    expect(
      awayName.compareDocumentPosition(awayRecord) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      awayRecord.compareDocumentPosition(awayLast) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(awayName).toHaveClass("font-bold");
    expect(within(home).getByText("60-53")).toBeInTheDocument();
    expect(within(home).getByText("3-2 in Last 10")).toBeInTheDocument();
    expect(within(home).getByText("Philadelphia Phillies")).toHaveClass(
      "font-bold",
    );
    expect(screen.queryByRole("button", { name: "Share" })).not.toBeInTheDocument();
    expect(screen.getByTestId("mlb-game-header-meta")).toBeInTheDocument();
    expect(screen.getByTestId("mlb-pregame-slab-away")).toHaveClass("h-[90px]");
  });

  it("renders Preview and team-name tabs", async () => {
    const user = userEvent.setup();
    const onTabChange = vi.fn();
    render(
      <MlbPregameBroadcastHeader
        detail={mlbScheduledDetail}
        activeTab="preview"
        onTabChange={onTabChange}
      />,
    );
    const tablist = screen.getByRole("tablist");
    const previewTab = screen.getByRole("tab", { name: "Preview" });
    expect(previewTab).toHaveAttribute("aria-selected", "true");
    expect(previewTab).toHaveTextContent("Preview");

    const awayTab = screen.getByRole("tab", { name: "Washington Nationals" });
    const homeTab = screen.getByRole("tab", {
      name: "Philadelphia Phillies",
    });
    expect(awayTab).toHaveTextContent("Washington Nationals");
    expect(homeTab).toHaveTextContent("Philadelphia Phillies");
    expect(tablist).toHaveTextContent("Washington Nationals");
    expect(tablist).toHaveTextContent("Philadelphia Phillies");

    await user.click(homeTab);
    expect(onTabChange).toHaveBeenCalledWith("home");
  });

  it("does not offer a Props tab", () => {
    render(
      <MlbPregameBroadcastHeader
        detail={mlbScheduledDetail}
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );
    expect(screen.queryByRole("tab", { name: "Props" })).not.toBeInTheDocument();
  });

  it("omits record and last-10 lines when null", () => {
    const detail = {
      ...mlbScheduledDetail,
      away: { ...mlbScheduledDetail.away, record: null, last10: null },
      home: { ...mlbScheduledDetail.home, record: null, last10: null },
    };
    render(
      <MlbPregameBroadcastHeader
        detail={detail}
        activeTab="preview"
        onTabChange={vi.fn()}
      />,
    );
    expect(screen.queryByText(/in Last 10/i)).not.toBeInTheDocument();
    expect(screen.queryByText("55-59")).not.toBeInTheDocument();
  });
});
