import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { CHROME_STICKY_HEAD, CHROME_TITLE_TOP } from "@/app/layouts/chrome";
import { MatchupsHeader } from "./MatchupsHeader";

function renderHeader(path = "/mlb/matchups") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <MatchupsHeader />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("MatchupsHeader", () => {
  it("places Games on the left with league pills for MLB, WNBA, NBA, and NFL", () => {
    renderHeader();

    const heading = screen.getByRole("heading", { name: "Games" });
    expect(heading).toHaveClass("chrome-title");
    expect(heading.parentElement).toHaveClass("chrome-title-row");
    expect(screen.getByTestId("matchups-header")).toHaveClass(
      CHROME_TITLE_TOP,
      ...CHROME_STICKY_HEAD.split(" "),
    );

    const leagues = screen.getByRole("navigation", { name: "Leagues" });
    expect(within(leagues).getByRole("link", { name: "MLB" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(leagues).getByRole("link", { name: "MLB" })).toHaveAttribute(
      "href",
      "/mlb/matchups",
    );
    expect(within(leagues).getByRole("link", { name: "WNBA" })).toHaveAttribute(
      "href",
      "/wnba/matchups",
    );
    expect(within(leagues).getByRole("link", { name: "NBA" })).toHaveAttribute(
      "href",
      "/nba/matchups",
    );
    expect(within(leagues).getByRole("link", { name: "NFL" })).toHaveAttribute(
      "href",
      "/nfl/matchups",
    );
  });

  it("marks WNBA current on the WNBA slate", () => {
    renderHeader("/wnba/matchups");
    const leagues = screen.getByRole("navigation", { name: "Leagues" });
    expect(within(leagues).getByRole("link", { name: "WNBA" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });
});
