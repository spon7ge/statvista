import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { buildGameDetailFixture } from "../lib/testFixtures";
import { WnbaFinalCenter } from "./WnbaFinalCenter";

describe("WnbaFinalCenter", () => {
  it("renders summary with play feed and shot chart under final center", () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <WnbaFinalCenter
            detail={buildGameDetailFixture({
              status: "final",
              statusLabel: "Final",
            })}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByTestId("wnba-game-header-banner")).toBeInTheDocument();
    expect(screen.getByTestId("wnba-play-feed")).toBeInTheDocument();
    expect(screen.getByText("Shot chart")).toBeInTheDocument();
  });

  it("switches to BoxScore on Boxscore tab", async () => {
    const user = userEvent.setup();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <WnbaFinalCenter
            detail={buildGameDetailFixture({
              status: "final",
              statusLabel: "Final",
              boxScore: {
                columns: ["MIN", "PTS"],
                away: [
                  {
                    name: "Kayla Thornton",
                    didNotPlay: false,
                    values: ["25", "6"],
                  },
                ],
                home: [
                  {
                    name: "Alyssa Thomas",
                    didNotPlay: false,
                    values: ["30", "12"],
                  },
                ],
              },
            })}
          />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await user.click(screen.getByRole("tab", { name: /boxscore/i }));
    expect(screen.getByText("Kayla Thornton")).toBeInTheDocument();
    expect(screen.queryByTestId("wnba-play-feed")).not.toBeInTheDocument();
    expect(screen.queryByTestId("wnba-shot-chart")).not.toBeInTheDocument();
  });
});
