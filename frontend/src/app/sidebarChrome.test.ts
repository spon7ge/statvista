import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { CHROME_PAGE_X } from "./layouts/chrome";

const css = readFileSync(
  resolve(dirname(fileURLToPath(import.meta.url)), "./ui.css"),
  "utf8",
);

function rule(selector: string): string {
  const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = css.match(new RegExp(`(?:^|\\n)${escaped}\\s*\\{([^}]+)\\}`));
  if (!match) {
    throw new Error(`missing CSS rule ${selector}`);
  }
  return match[1];
}

function ruleInMedia(media: string, selector: string): string {
  const mediaEscaped = media.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const selEscaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const blocks = css.matchAll(
    new RegExp(`@media \\(${mediaEscaped}\\)\\s*\\{([\\s\\S]*?)\\n\\}`, "g"),
  );
  for (const block of blocks) {
    const match = block[1]?.match(new RegExp(`${selEscaped}\\s*\\{([^}]+)\\}`));
    if (match?.[1]) return match[1];
  }
  throw new Error(`missing CSS rule ${selector} in @media (${media})`);
}

describe("sidebar chrome matches StatMuse width and type", () => {
  it("sets the desktop rail and mobile drawer to 237px", () => {
    expect(rule(".site-aside")).toMatch(/width:\s*237px/);
    expect(rule(".site-drawer")).toMatch(/width:\s*237px/);
    expect(rule(".site-aside")).not.toMatch(/width:\s*210px/);
    expect(rule(".site-drawer")).not.toMatch(/width:\s*210px/);
  });

  it("uses 18px regular Public Sans with 27px line height", () => {
    const navLink = rule(".nav-link");
    expect(navLink).toMatch(/font-family:\s*var\(--font-ui\)/);
    expect(navLink).toMatch(/font-size:\s*18px/);
    expect(navLink).toMatch(/font-weight:\s*400/);
    expect(navLink).toMatch(/line-height:\s*27px/);
    expect(navLink).not.toMatch(/font-size:\s*15px/);
    expect(navLink).not.toMatch(/font-weight:\s*var\(--font-weight-ui\)/);
  });

  it("uses 10px 14px panel padding, 18px radius, and 13px icon gap", () => {
    expect(rule(".nav-panel")).toMatch(/gap:\s*9px/);
    expect(rule(".nav-panel")).toMatch(/padding:\s*10px 14px/);
    expect(rule(".nav-panel")).toMatch(/border-radius:\s*18px/);
    expect(rule(".nav-panel")).toMatch(/margin-bottom:\s*13px/);
    expect(rule(".nav-link")).toMatch(/gap:\s*13px/);
    expect(rule(".nav-link")).toMatch(/padding:\s*0/);
  });

  it("keeps the brand mark at 48px by 34px", () => {
    expect(rule(".wordmark-mark")).toMatch(/width:\s*48px/);
    expect(rule(".wordmark-mark")).toMatch(/height:\s*var\(--text-34\)/);
    expect(rule(".wordmark-mark")).not.toMatch(/width:\s*var\(--text-34\)/);
  });

  it("pads the 237px sidebar 22px on the left and 5px on the right", () => {
    expect(rule(".sidebar")).toMatch(/width:\s*237px/);
    expect(rule(".sidebar")).toMatch(/padding-left:\s*22px/);
    expect(rule(".sidebar")).toMatch(/padding-right:\s*5px/);
    expect(rule(".sidebar")).toMatch(/flex-direction:\s*column/);
    expect(rule(".nav-scroll")).toMatch(/flex-direction:\s*column/);
    expect(rule(".nav-brand")).toMatch(/margin-bottom:\s*0/);
  });

  it("keeps a 13px gap from the tab bar to the page", () => {
    const desktopShell = ruleInMedia("min-width: 1024px", ".shell");
    expect(desktopShell).toMatch(/gap:\s*13px/);
    expect(desktopShell).not.toMatch(/padding-left:\s*22px/);
    expect(CHROME_PAGE_X).toContain("lg:pl-0");
    expect(CHROME_PAGE_X).not.toContain("sm:pl-0");
    expect(CHROME_PAGE_X).not.toContain("sm:pl-2");
  });

  it("hides the sidebar title and rail below 1024px", () => {
    expect(rule(".site-aside")).toMatch(/display:\s*none/);
    expect(ruleInMedia("min-width: 1024px", ".site-aside")).toMatch(
      /display:\s*flex/,
    );
    expect(ruleInMedia("min-width: 1024px", ".site-header")).toMatch(
      /display:\s*none/,
    );
    expect(() => ruleInMedia("min-width: 640px", ".site-aside")).toThrow(
      /missing CSS rule/,
    );
  });

  it("dims the page with a translucent drawer backdrop", () => {
    const backdrop = rule(".site-drawer-backdrop");
    expect(backdrop).toMatch(/background:\s*rgb\(\s*0\s+0\s+0\s*\/\s*0\.\d+\s*\)/);
    expect(backdrop).not.toMatch(/background:\s*var\(--black\)/);
  });
});
