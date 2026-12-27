/** Named container so boards switch to two columns from the game column width. */
export const NFL_GAME_WRAP =
  "@container/game flex w-full flex-col gap-[13px]";

export const NFL_HEADER_TOP =
  "flex h-[45px] items-start gap-[13px] rounded-t-[16px] border-x border-t border-line bg-c2 px-[13px] py-[9px]";

/** Direct child of the game wrap so the banner can stay pinned while the page scrolls. */
export const NFL_HEADER_BANNER =
  "sticky top-12 z-20 -mt-[13px] flex h-[90px] overflow-clip lg:top-0";

export const NFL_HEADER_TABS =
  "-mt-[13px] rounded-b-[16px] border-x border-b border-line bg-c2";

export const NFL_BOARDS =
  "gap-[13px] space-y-[13px] @[648px]/game:columns-2";

export const NFL_PREVIEW_GRID =
  "grid items-start gap-[13px] @[648px]/game:grid-cols-2";

export const NFL_PREVIEW_COLUMN = "flex min-w-0 flex-col gap-[13px]";

/** Team tabs keep leaders above season averages instead of splitting them across columns. */
export const NFL_STACK = "flex flex-col gap-[13px]";

export const NFL_BOARD =
  "nba-board relative break-inside-avoid-column overflow-clip rounded-[16px] border border-line bg-c2 !px-[13px] !py-[9px]";

export const NFL_BOARD_FLUSH =
  "nba-board relative break-inside-avoid-column overflow-clip rounded-[16px] border border-line bg-c2 !p-0";
