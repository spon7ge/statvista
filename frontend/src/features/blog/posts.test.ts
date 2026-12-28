import { describe, expect, it } from "vitest";
import { BLOG_POSTS, getPost } from "./posts";

describe("blog posts catalog", () => {
  it("lists the hot last five post with list fields", () => {
    expect(BLOG_POSTS).toHaveLength(2);
    const post = BLOG_POSTS[1];
    expect(post.slug).toBe("how-much-is-a-hot-last-five-worth");
    expect(post.category).toBe("Prop Research");
    expect(post.title).toBe("How Much Is a Hot Last Five Worth?");
    expect(post.excerpt.endsWith("?")).toBe(true);
    expect(post.topics).toBe("L5 form, hit rates, minutes, and regression");
    expect(post.publishedOn).toBe("2026-12-23");
    expect(post.readMinutes).toBe(6);
    expect(post.body.length).toBeGreaterThan(0);
    expect(post).not.toHaveProperty("accentLabel");
    expect(post).not.toHaveProperty("accentClassName");
  });

  it("lists the newest post first", () => {
    expect(BLOG_POSTS[0].slug).toBe(
      "translating-financial-markets-to-sports-betting",
    );
    const dates = BLOG_POSTS.map((post) => post.publishedOn);
    expect(dates).toEqual([...dates].sort().reverse());
  });

  it("looks up by slug and misses unknown", () => {
    expect(getPost("how-much-is-a-hot-last-five-worth")?.title).toMatch(
      /hot last five/i,
    );
    expect(getPost("when-analytics-lie-2026-knicks")).toBeUndefined();
    expect(getPost("missing")).toBeUndefined();
  });
});
