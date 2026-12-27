import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { buildNflGameDetailFixture } from "./testFixtures";
import { NflField } from "./NflField";

describe("NflField", () => {
  it("keeps the away team on the left and the home team on the right", () => {
    render(<NflField detail={buildNflGameDetailFixture()} />);

    expect(screen.getByTestId("nfl-field-endzone-left")).toHaveTextContent("NE");
    expect(screen.getByTestId("nfl-field-endzone-right")).toHaveTextContent("KC");
    expect(screen.getByTestId("nfl-field-ball")).toHaveAttribute(
      "data-yards-from-own",
      "87",
    );
    expect(screen.getByTestId("nfl-field-los")).toBeInTheDocument();
    expect(screen.getByTestId("nfl-field-first-down")).toBeInTheDocument();
    expect(
      screen.getByText("KC ball · 2nd & 7 at NE 13"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("K.Walker up the middle to NE 13 for 3 yards (G.Jacas)."),
    ).toBeInTheDocument();
  });

  it("draws the x.com field image with 20/50 numbers and the home logo at midfield", () => {
    render(
      <NflField
        detail={buildNflGameDetailFixture({
          home: {
            ...buildNflGameDetailFixture().home,
            logoUrl: "https://a.espncdn.com/i/teamlogos/nfl/500/kc.png",
          },
        })}
      />,
    );

    expect(screen.getByRole("img", { name: "Football field for NE at KC" })).toBeInTheDocument();
    expect(screen.getByTestId("nfl-field-surface")).toHaveAttribute(
      "href",
      expect.stringContaining("nfl-field.png"),
    );
    expect(screen.getByTestId("nfl-field-yard-20-left")).toHaveTextContent("20");
    expect(screen.getByTestId("nfl-field-yard-50")).toHaveTextContent("50");
    expect(screen.getByTestId("nfl-field-yard-20-right")).toHaveTextContent("20");
    expect(screen.queryByTestId("nfl-field-midfield-mark")).not.toBeInTheDocument();
    expect(screen.getByTestId("nfl-field-midfield-logo")).toHaveAttribute(
      "href",
      "https://a.espncdn.com/i/teamlogos/nfl/500/kc.png",
    );
    expect(screen.getByTestId("nfl-field-pin")).toBeInTheDocument();
  });

  it("keeps away on the left when the away team has the ball", () => {
    render(
      <NflField
        detail={buildNflGameDetailFixture({
          situation: {
            possessionTeamId: "17",
            down: 1,
            distance: 10,
            yardLine: 25,
            yardsToEndzone: 75,
            downDistanceText: "1st & 10 at NE 25",
            possessionText: "NE 25",
            lastPlayText: "T.DeVito pass complete to E.Raridon.",
          },
        })}
      />,
    );

    expect(screen.getByTestId("nfl-field-endzone-left")).toHaveTextContent("NE");
    expect(screen.getByTestId("nfl-field-endzone-right")).toHaveTextContent("KC");
    expect(screen.getByTestId("nfl-field-ball")).toHaveAttribute(
      "data-yards-from-own",
      "25",
    );
  });

  it("hides the ball and markers when situation is missing", () => {
    render(
      <NflField
        detail={buildNflGameDetailFixture({
          situation: null,
          lastPlayText: "Kickoff",
        })}
      />,
    );

    expect(screen.getByTestId("nfl-field")).toBeInTheDocument();
    expect(screen.queryByTestId("nfl-field-ball")).not.toBeInTheDocument();
    expect(screen.queryByTestId("nfl-field-pin")).not.toBeInTheDocument();
    expect(screen.queryByTestId("nfl-field-los")).not.toBeInTheDocument();
    expect(screen.queryByTestId("nfl-field-first-down")).not.toBeInTheDocument();
    expect(screen.getByText("Kickoff")).toBeInTheDocument();
  });
});
