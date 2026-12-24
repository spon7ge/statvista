import { describe, expect, it } from "vitest";
import {
  nbaHeaderLogoMaxWidthPx,
  nbaHeaderLogoRenderSize,
} from "./nbaHeaderLogoSize";

describe("nbaHeaderLogoRenderSize", () => {
  it("keeps a tightly cropped square mark at the 90px header size", () => {
    expect(
      nbaHeaderLogoRenderSize({
        naturalWidth: 200,
        naturalHeight: 200,
        contentWidth: 200,
        contentHeight: 200,
      }),
    ).toEqual({ width: 90, height: 90 });
  });

  it("scales a padded square mark so the visible art fills the header height", () => {
    expect(
      nbaHeaderLogoRenderSize({
        naturalWidth: 500,
        naturalHeight: 500,
        contentWidth: 347,
        contentHeight: 460,
      }),
    ).toEqual({ width: 98, height: 98 });
  });

  it("scales a wide padded mark until the visible art fills the header height", () => {
    expect(
      nbaHeaderLogoRenderSize({
        naturalWidth: 500,
        naturalHeight: 500,
        contentWidth: 460,
        contentHeight: 282,
      }),
    ).toEqual({ width: 160, height: 160 });
  });

  it("caps wide marks on a narrow header so they do not cover the team name", () => {
    expect(
      nbaHeaderLogoRenderSize({
        naturalWidth: 500,
        naturalHeight: 500,
        contentWidth: 460,
        contentHeight: 282,
        maxWidthPx: 90,
      }),
    ).toEqual({ width: 90, height: 90 });
  });
});

describe("nbaHeaderLogoMaxWidthPx", () => {
  it("keeps header logos at the original 90px width on a phone", () => {
    expect(nbaHeaderLogoMaxWidthPx(390)).toBe(90);
  });

  it("allows padded marks to grow on a desktop header", () => {
    expect(nbaHeaderLogoMaxWidthPx(1280)).toBe(160);
  });
});

