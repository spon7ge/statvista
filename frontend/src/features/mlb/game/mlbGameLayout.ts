/** Named container so boards switch to two columns from the game column width. */
export const MLB_GAME_WRAP =
  "@container/game flex w-full flex-col gap-[13px]";

export const MLB_HEADER_TOP =
  "flex h-[45px] items-start gap-[13px] rounded-t-[16px] border-x border-t border-line bg-c2 px-[13px] py-[9px]";

/** Direct child of the game wrap so the banner can stay pinned while the page scrolls. */
export const MLB_HEADER_BANNER =
  "sticky top-12 z-20 -mt-[13px] flex h-[90px] overflow-clip lg:top-0";

export const MLB_HEADER_TABS =
  "-mt-[13px] rounded-b-[16px] border-x border-b border-line bg-c2";

export const MLB_BOARDS =
  "gap-[13px] space-y-[13px] @[648px]/game:columns-2";

export const MLB_PREVIEW_GRID =
  "grid items-start gap-[13px] @[648px]/game:grid-cols-2";

export const MLB_PREVIEW_COLUMN = "flex min-w-0 flex-col gap-[13px]";

export const MLB_STACK = "flex flex-col gap-[13px]";

export const MLB_BOARD =
  "nba-board relative break-inside-avoid-column overflow-clip rounded-[16px] border border-line bg-c2 !px-[13px] !py-[9px]";

export const MLB_BOARD_FLUSH =
  "nba-board relative break-inside-avoid-column overflow-clip rounded-[16px] border border-line bg-c2 !p-0";

/** Relative luminance 0–1 for choosing light vs dark text on team-color cards. */
function relativeLuminance(hex: string): number {
  const raw = hex.replace("#", "").trim();
  if (!/^[0-9a-fA-F]{6}$/.test(raw)) return 0;
  const channel = (offset: number) => {
    const value = parseInt(raw.slice(offset, offset + 2), 16) / 255;
    return value <= 0.03928
      ? value / 12.92
      : ((value + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

/** Dark ink on a light team color, light ink on a dark team color. */
export function mlbSlabInk(color: string): string {
  return relativeLuminance(color) > 0.45 ? "text-c1" : "text-c3";
}
