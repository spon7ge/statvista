import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { NflOpenPlayerProvider } from "@/features/nfl/player/openPlayer";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflInjuryReport } from "./NflInjuryReport";

const detail = buildNflGameDetailFixture({
  injuries: {
    away: [
      {
        name: "Dylan Horton",
        position: "DE",
        status: "Injured Reserve",
        detail: "Achilles",
      },
    ],
    home: [],
  },
});

describe("NflInjuryReport", () => {
  it("links injury-report names to the NFL profile when the provider is present", () => {
    render(
      <MemoryRouter>
        <NflOpenPlayerProvider>
          <NflInjuryReport detail={detail} />
        </NflOpenPlayerProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole("link", { name: "Dylan Horton" })).toHaveAttribute(
      "href",
      "/nfl/players/dylan-horton",
    );
  });

  it("leaves injury-report names unlinked without the provider", () => {
    render(<NflInjuryReport detail={detail} />);
    expect(screen.getByText("Dylan Horton")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Dylan Horton" })).toBeNull();
  });
});
