import { HOT_LAST_FIVE_POST } from "./hotLastFivePost";
import { MARKETS_TO_BETTING_POST } from "./marketsToBettingPost";

/** A plain string is a paragraph. */
export type BlogBlock =
  | string
  | { type: "heading"; text: string }
  | {
      type: "image";
      src: string;
      alt: string;
      width: number;
      height: number;
    }
  | {
      type: "table";
      head: readonly [string, string];
      rows: readonly (readonly [string, string])[];
    }
  | { type: "note"; text: string };

export type BlogPost = {
  slug: string;
  category: string;
  title: string;
  excerpt: string;
  topics: string;
  publishedOn: string;
  readMinutes: number;
  body: readonly BlogBlock[];
};

export const BLOG_POSTS: readonly BlogPost[] = [
  MARKETS_TO_BETTING_POST,
  HOT_LAST_FIVE_POST,
] as const;

export function getPost(slug: string): BlogPost | undefined {
  return BLOG_POSTS.find((post) => post.slug === slug);
}

export function formatBlogDate(isoDate: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate);
  if (!match) {
    throw new Error(`Invalid blog date: ${isoDate}`);
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}
