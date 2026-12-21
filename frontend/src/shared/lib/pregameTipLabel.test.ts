import { describe, expect, it } from "vitest";
import { formatPregameTipLabel } from "./pregameTipLabel";

describe("formatPregameTipLabel", () => {
  const todayAfternoonEt = new Date("2026-12-21T20:00:00Z");

  it("uses the ET tip date from the status label when gameDate is the UTC day", () => {
    expect(
      formatPregameTipLabel({
        statusLabel: "12/21 - 7:00 PM EST",
        gameDate: "2026-12-22",
        now: todayAfternoonEt,
      }),
    ).toBe("Today 7:00 PM");
  });

  it("drops the timezone and keeps AM/PM", () => {
    expect(
      formatPregameTipLabel({
        statusLabel: "3:40 PM ET",
        gameDateLabel: "Today",
        now: todayAfternoonEt,
      }),
    ).toBe("Today 3:40 PM");
  });

  it("uses a short date when the game is not today", () => {
    expect(
      formatPregameTipLabel({
        statusLabel: "Sun, July 30 at 7:00 PM EDT",
        now: todayAfternoonEt,
      }),
    ).toBe("Jul 30 7:00 PM");
  });
});
