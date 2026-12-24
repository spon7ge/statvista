import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflProjectedStarters } from "./NflProjectedStarters";

const detail = buildNflGameDetailFixture({
  projectedStarters: {
    note: "from each team's depth chart",
    away: [{ jersey: "10", name: "C.J. Stroud", position: "QB", gtd: false }],
    home: [{ jersey: "15", name: "Patrick Mahomes", position: "QB", gtd: false }],
  },
});

describe("NflProjectedStarters", () => {
  it("links starter names to the NFL profile when the provider is present", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflProjectedStarters detail={detail} />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "C.J. Stroud" })).toHaveAttribute(
      "href",
      "/nfl/players/cj-stroud",
    );
  });

  it("leaves starter names unlinked without the provider", () => {
    render(<NflProjectedStarters detail={detail} />);
    expect(screen.getByText("C.J. Stroud")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "C.J. Stroud" })).toBeNull();
  });
});
