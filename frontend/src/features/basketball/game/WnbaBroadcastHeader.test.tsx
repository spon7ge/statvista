import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { detail } from "../lib/testFixtures";
import { WnbaBroadcastHeader } from "./WnbaBroadcastHeader";

describe("WnbaBroadcastHeader", () => {
  it("renders NBA-style meta and score banner without venue or tabs", () => {
    render(<WnbaBroadcastHeader detail={detail} />);

    expect(screen.getByText(detail.statusLabel)).toBeInTheDocument();
    expect(screen.queryByText(detail.venue!)).not.toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();

    const meta = screen.getByTestId("wnba-game-header-meta");
    const banner = screen.getByTestId("wnba-game-header-banner");
    expect(meta).toHaveClass("h-[45px]");
    expect(banner).toHaveClass("h-[90px]", "sticky");
    expect(
      screen.getByText(detail.statusLabel).compareDocumentPosition(banner) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("renders team abbrevs and scores in colored slabs", () => {
    render(<WnbaBroadcastHeader detail={detail} />);

    expect(screen.getByText(detail.away.abbrev)).toBeInTheDocument();
    expect(screen.getByText(detail.home.abbrev)).toBeInTheDocument();
    expect(screen.getByText(String(detail.away.score))).toBeInTheDocument();
    expect(screen.getByText(String(detail.home.score))).toBeInTheDocument();

    const awaySlab = screen.getByTestId("wnba-score-slab-away");
    const homeSlab = screen.getByTestId("wnba-score-slab-home");
    expect(awaySlab).toHaveStyle({ backgroundColor: "rgb(55, 0, 77)" });
    expect(homeSlab).toHaveStyle({ backgroundColor: "rgb(32, 23, 71)" });
  });
});
