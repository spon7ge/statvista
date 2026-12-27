import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { makeFill, ShotChart, toFullCourtPoint, toWnbaCourtPoint } from "./ShotChart";
import { detail } from "../lib/testFixtures";

describe("toFullCourtPoint", () => {
  it("maps away (left) shots from the left basket along court length", () => {
    expect(toFullCourtPoint({ x: 25, y: 5 }, "left")).toEqual({
      cx: 50,
      cy: 250,
    });
  });

  it("maps home (right) shots mirrored from the right basket", () => {
    expect(toFullCourtPoint({ x: 25, y: 5 }, "right")).toEqual({
      cx: 890,
      cy: 250,
    });
  });
});

describe("toWnbaCourtPoint", () => {
  it("maps a rim shot from the basket onto the left rim", () => {
    const point = toWnbaCourtPoint({ x: 25, y: 0 }, "left");
    expect(point.cx).toBeCloseTo(146.35, 2);
    expect(point.cy).toBe(290);
  });

  it("maps home shots mirrored from the right basket", () => {
    const point = toWnbaCourtPoint({ x: 25, y: 0 }, "right");
    expect(point.cx).toBeCloseTo(1042.65, 2);
    expect(point.cy).toBe(290);
  });
});

describe("ShotChart", () => {
  it("exposes a shot chart label and full-court aria label", () => {
    render(<ShotChart detail={detail} />);
    expect(
      screen.getByRole("heading", { name: /shot chart/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /full-court shot chart/i }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("wnba-shot-chart")).toBeInTheDocument();
  });

  it("shows per-team FGM/FGA on the bottom left and right", () => {
    render(<ShotChart detail={detail} />);
    // Fixture: away made 1/1, home missed 0/1.
    expect(screen.getByText(`${detail.away.abbrev} 1/1`)).toBeInTheDocument();
    expect(screen.getByText(`${detail.home.abbrev} 0/1`)).toBeInTheDocument();
    expect(screen.queryByText("Data: ESPN")).not.toBeInTheDocument();
  });

  it("places team totals under the WNBA court at the court width", () => {
    render(<ShotChart detail={detail} />);
    const wrap = screen.getByTestId("shot-chart-court");
    expect(wrap).toContainElement(
      screen.getByRole("img", { name: /top-down court/i }),
    );
    expect(wrap).toContainElement(
      screen.getByText(`${detail.away.abbrev} 1/1`),
    );
    expect(wrap).toContainElement(
      screen.getByText(`${detail.home.abbrev} 0/1`),
    );
  });

  it("aligns WNBA team totals with the hardwood, not the rims", () => {
    render(<ShotChart detail={detail} />);
    const totals = screen.getByText(`${detail.away.abbrev} 1/1`).parentElement;
    expect(totals).toHaveStyle({
      paddingLeft: `${(90 / 1189) * 100}%`,
      paddingRight: `${((1189 - 1099) / 1189) * 100}%`,
    });
  });

  it("shows both teams' shots by default on opposite baskets", () => {
    render(<ShotChart detail={detail} />);
    expect(screen.getByRole("img", { name: /A\. Player/ })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /B\. Player/ })).toBeInTheDocument();
  });

  it("filters shots by period with Scores-style pills", async () => {
    const user = userEvent.setup();
    const withPeriods = {
      ...detail,
      shots: [
        {
          id: "s1",
          teamId: detail.away.id,
          playerName: "A. Player",
          made: true,
          x: 25,
          y: 5,
          period: 1,
          clock: "8:00",
        },
        {
          id: "s2",
          teamId: detail.home.id,
          playerName: "B. Player",
          made: false,
          x: 20,
          y: 10,
          period: 2,
          clock: "7:00",
        },
        {
          id: "s3",
          teamId: detail.away.id,
          playerName: "C. Player",
          made: true,
          x: 30,
          y: 12,
          period: 3,
          clock: "6:00",
        },
      ],
      fgMade: 2,
      fgAttempted: 3,
    };
    render(<ShotChart detail={withPeriods} />);

    expect(screen.getByRole("button", { name: "All" })).toHaveClass(
      "bg-[var(--white)]",
      "text-c1",
    );
    expect(screen.getByRole("button", { name: "All" })).not.toHaveClass(
      "text-black",
    );
    expect(screen.getByRole("button", { name: "1Q" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "2Q" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "3Q" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "1Q" }));
    expect(screen.getByRole("button", { name: "1Q" })).toHaveClass(
      "bg-[var(--white)]",
      "text-c1",
    );
    expect(screen.getByRole("button", { name: "All" })).not.toHaveClass(
      "bg-[var(--white)]",
    );
    expect(screen.getByRole("img", { name: /A\. Player/ })).toBeInTheDocument();
    expect(
      screen.queryByRole("img", { name: /B\. Player/ }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("img", { name: /C\. Player/ }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(`${detail.away.abbrev} 1/1`)).toBeInTheDocument();
    expect(screen.getByText(`${detail.home.abbrev} 0/0`)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "All" }));
    expect(screen.getByRole("img", { name: /A\. Player/ })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /B\. Player/ })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /C\. Player/ })).toBeInTheDocument();
    expect(screen.getByText(`${detail.away.abbrev} 2/2`)).toBeInTheDocument();
    expect(screen.getByText(`${detail.home.abbrev} 0/1`)).toBeInTheDocument();
  });

  it("wraps content in the quiet GameSection surface", () => {
    render(<ShotChart detail={detail} />);
    expect(screen.getByTestId("wnba-shot-chart")).toHaveClass(
      "game-section",
      "bg-c2",
      "nba-board",
      "!px-[13px]",
      "!py-[9px]",
    );
  });

  it("draws the x.com top-down court without a center logo", () => {
    const withLogo = {
      ...detail,
      home: {
        ...detail.home,
        logoUrl: "https://example.com/mercury.png",
      },
    };
    const { container } = render(<ShotChart detail={withLogo} />);
    const court = screen.getByRole("img", { name: /top-down court/i });
    expect(court).toHaveAttribute(
      "src",
      expect.stringContaining("wnba-court.webp"),
    );
    expect(
      container.querySelector('image[href="https://example.com/mercury.png"]'),
    ).toBeNull();
    expect(container.querySelector("svg image")).toHaveAttribute(
      "href",
      expect.stringContaining("wnba-court-pads.png"),
    );
  });

  it("marks makes with a filled O and misses with an X", () => {
    render(<ShotChart detail={detail} />);
    const made = screen.getByRole("img", { name: /A\. Player made shot/ });
    const miss = screen.getByRole("img", { name: /B\. Player missed shot/ });
    expect(made.querySelector("circle")).toHaveAttribute("stroke", "#fff");
    expect(miss.querySelector("path")).toBeInTheDocument();
    expect(miss.querySelector("circle")).toBeNull();
  });

  it("draws makes on top of misses", () => {
    const { container } = render(<ShotChart detail={detail} />);
    const order = [...container.querySelectorAll("[data-shot-id]")].map((el) =>
      el.getAttribute("data-shot-id"),
    );
    expect(order).toEqual(["s2", "s1"]);
  });
});

describe("makeFill", () => {
  it("keeps colors that already stand out on the dimmed court", () => {
    expect(makeFill("#C4CED4")).toBe("#C4CED4");
  });

  it("lightens navy but keeps it blue", () => {
    const fill = makeFill("#002B5C");
    const [red, , blue] = [1, 3, 5].map((i) => parseInt(fill.slice(i, i + 2), 16));
    expect(blue).toBeGreaterThan(200);
    expect(blue! - red!).toBeGreaterThan(80);
  });

  it("lightens black and leaves non-hex colors alone", () => {
    expect(makeFill("#000000")).not.toBe("#000000");
    expect(makeFill("rgb(0, 0, 0)")).toBe("rgb(0, 0, 0)");
  });
});

const nbaDetail = {
  ...detail,
  league: "nba" as const,
  away: { ...detail.away, abbrev: "IND", name: "Indiana Pacers" },
  home: { ...detail.home, abbrev: "UTAH", name: "Utah Jazz" },
  shots: [
    {
      id: "s1",
      teamId: detail.away.id,
      playerName: "A. Player",
      made: true,
      x: 25,
      y: 0,
      period: 1,
      clock: "8:00",
    },
    {
      id: "s2",
      teamId: detail.home.id,
      playerName: "B. Player",
      made: false,
      x: 20,
      y: 10,
      period: 1,
      clock: "7:00",
    },
  ],
};

describe("NBA ShotChart", () => {
  it("draws the home team's 2D court", () => {
    render(<ShotChart detail={nbaDetail} />);
    const court = screen.getByRole("img", { name: /utah jazz court/i });
    expect(court).toHaveAttribute(
      "src",
      expect.stringContaining("nba-courts/uta.webp"),
    );
    expect(screen.queryByRole("img", { name: /full-court shot chart/i })).toBeInTheDocument();
  });

  it("crops empty court margins so the hardwood fills the card", () => {
    render(<ShotChart detail={nbaDetail} />);
    expect(
      screen.getByRole("img", { name: /full-court shot chart/i }),
    ).toHaveAttribute("viewBox", "20 89 1129 599");
  });

  it("maps a rim shot from the basket onto the left rim", () => {
    const { container } = render(<ShotChart detail={nbaDetail} />);
    const made = container.querySelector('[data-shot-id="s1"]');
    expect(made).toHaveAttribute("data-cx", "138.91");
    expect(made).toHaveAttribute("data-cy", "387");
  });

  it("marks makes with a filled O and misses with an X", () => {
    const { container } = render(<ShotChart detail={nbaDetail} />);
    const made = container.querySelector('[data-shot-id="s1"] circle');
    const miss = container.querySelector('[data-shot-id="s2"]');
    expect(made).toHaveAttribute("fill", makeFill(nbaDetail.away.color));
    expect(made).toHaveAttribute("stroke", "#fff");
    expect(miss?.querySelector("path")).toBeInTheDocument();
    expect(miss?.querySelector("circle")).toBeNull();
  });

  it("draws makes on top of misses", () => {
    const { container } = render(<ShotChart detail={nbaDetail} />);
    const order = [...container.querySelectorAll("[data-shot-id]")].map((el) =>
      el.getAttribute("data-shot-id"),
    );
    expect(order).toEqual(["s2", "s1"]);
  });

  it("shows only makes or only misses without changing the totals", async () => {
    const user = userEvent.setup();
    const { container } = render(<ShotChart detail={nbaDetail} />);
    const ids = () =>
      [...container.querySelectorAll("[data-shot-id]")].map((el) =>
        el.getAttribute("data-shot-id"),
      );
    const made = screen.getByRole("button", { name: "Made" });
    const missed = screen.getByRole("button", { name: "Missed" });

    await user.click(made);
    expect(made).toHaveAttribute("aria-pressed", "true");
    expect(ids()).toEqual(["s1"]);
    expect(screen.getByText("IND 1/1")).toBeInTheDocument();
    expect(screen.getByText("UTAH 0/1")).toBeInTheDocument();

    await user.click(missed);
    expect(ids()).toEqual(["s2"]);

    await user.click(missed);
    expect(ids()).toEqual(["s2", "s1"]);
  });

  it("keeps the home-team 2D court for NBA games", () => {
    render(<ShotChart detail={nbaDetail} />);
    expect(
      screen.getByRole("img", { name: /utah jazz court/i }),
    ).toHaveAttribute("src", expect.stringContaining("nba-courts/uta.webp"));
    expect(
      screen.queryByRole("img", { name: /top-down court/i }),
    ).not.toBeInTheDocument();
  });

  it("places team totals under the NBA court at the court width", () => {
    render(<ShotChart detail={nbaDetail} />);
    const wrap = screen.getByTestId("shot-chart-court");
    expect(wrap).toHaveClass("-mx-[13px]");
    expect(wrap).toContainElement(
      screen.getByRole("img", { name: /utah jazz court/i }),
    );
    expect(wrap).toContainElement(screen.getByText("IND 1/1"));
    expect(wrap).toContainElement(screen.getByText("UTAH 0/1"));
  });

  it("aligns NBA team totals with the hardwood, not the rims", () => {
    render(<ShotChart detail={nbaDetail} />);
    const totals = screen.getByText("IND 1/1").parentElement;
    expect(totals).toHaveStyle({
      paddingLeft: `${((83 - 20) / 1129) * 100}%`,
      paddingRight: `${((20 + 1129 - 1084) / 1129) * 100}%`,
    });
  });
});
