/**
 * Top inset for the sidebar wordmark and page titles that should sit
 * on the same row (e.g. Props, Games). Keep these in lockstep.
 * Page title row is 1.5rem; the wordmark type is `--text-34`.
 */
export const CHROME_TITLE_TOP = "pt-8";

/**
 * Keeps a page title block (Games, Props, Simulations, About, Blog, FAQ, Contact) in view
 * while the column scrolls. Do not put this on the sidebar.
 */
export const CHROME_STICKY_HEAD = "sticky top-12 z-20 bg-c1 pb-3 lg:top-0";

/** Horizontal page pad: the shell gap sits between the rail and content. */
export const CHROME_PAGE_X = "px-4 lg:pl-0 lg:pr-6";

/** Cancels the page's right pad once the chrome rail is on screen. */
export const CHROME_GAMES_MAIN = "md:pr-0";
