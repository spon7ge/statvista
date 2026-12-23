import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MlbFinalBroadcastHeader } from "./MlbFinalBroadcastHeader";
import { mlbFinalDetail } from "../lib/testFixtures";

describe("MlbFinalBroadcastHeader", () => {
  it("renders Today, Final, records, and split scores", () => {
    render(
      <MlbFinalBroadcastHeader
        detail={mlbFinalDetail}
        activeTab="summary"
        onTabChange={vi.fn()}
      />,
    );
    expect(screen.getByTestId("mlb-game-header-banner")).toBeInTheDocument();
    expect(screen.getByText("Today")).toBeInTheDocument();
    expect(screen.getByText("Final")).toBeInTheDocument();
    expect(screen.getByText("58-55")).toBeInTheDocument();
    expect(
      screen.getByText(String(mlbFinalDetail.away.score)),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText(/share/i)).not.toBeInTheDocument();
  });

  it("renders Summary and Boxscore tabs under the score header", async () => {
    const user = userEvent.setup();
    const onTabChange = vi.fn();
    render(
      <MlbFinalBroadcastHeader
        detail={mlbFinalDetail}
        activeTab="summary"
        onTabChange={onTabChange}
      />,
    );

    const banner = screen.getByTestId("mlb-game-header-banner");
    const tablist = screen.getByRole("tablist", {
      name: /game details/i,
    });
    expect(
      banner.compareDocumentPosition(tablist) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();

    expect(screen.getByRole("tab", { name: /summary/i })).toHaveAttribute(
      "aria-selected",
      "true",
    );

    await user.click(screen.getByRole("tab", { name: /boxscore/i }));
    expect(onTabChange).toHaveBeenCalledWith("boxscore");
  });

  it("centers larger logos in each team score slab when logo URLs exist", () => {
    const detail = {
      ...mlbFinalDetail,
      away: {
        ...mlbFinalDetail.away,
        logoUrl: "https://example.com/away.svg",
      },
      home: {
        ...mlbFinalDetail.home,
        logoUrl: "https://example.com/home.svg",
      },
    };
    render(
      <MlbFinalBroadcastHeader
        detail={detail}
        activeTab="summary"
        onTabChange={vi.fn()}
      />,
    );

    const awayLogo = screen.getByTestId("mlb-final-logo-away");
    const homeLogo = screen.getByTestId("mlb-final-logo-home");
    expect(awayLogo.querySelector("img")).toHaveClass("h-[90px]");
    expect(homeLogo.querySelector("img")).toHaveClass("h-[90px]");
  });
});
