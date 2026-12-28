import { describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { render, screen } from "@testing-library/react";
import { BlogIndex } from "./BlogIndex";

describe("BlogIndex", () => {
  it("lists the posts as text with no image block", () => {
    render(
      <MemoryRouter>
        <BlogIndex />
      </MemoryRouter>,
    );
    const card = screen.getByRole("link", {
      name: /hot last five/i,
    });
    expect(card).toHaveAttribute(
      "href",
      "/blog/how-much-is-a-hot-last-five-worth",
    );
    expect(screen.getByText("Prop Research")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", {
        name: "How Much Is a Hot Last Five Worth?",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/how much of it carries into the next one\?$/),
    ).toBeInTheDocument();
    expect(
      screen.getByText("L5 form, hit rates, minutes, and regression"),
    ).toBeInTheDocument();
    expect(screen.getByText("Dec 23, 2026")).toBeInTheDocument();
    const readTime = screen.getByText("6 min read");
    expect(readTime.className).toMatch(/rounded-full/);
    expect(readTime.className).toMatch(/bg-\[var\(--white\)\]/);
    expect(screen.queryByText("LINES")).not.toBeInTheDocument();
    expect(screen.queryByText("FORM")).not.toBeInTheDocument();
    expect(screen.queryByText("Playoff Analytics")).not.toBeInTheDocument();
    expect(
      screen.queryByText("When Analytics Lie: How the 2026 Knicks Won It All"),
    ).not.toBeInTheDocument();
    const list = screen.getByTestId("blog-index-grid");
    expect(list.className).toMatch(/blog-content/);
    expect(list.className).toMatch(/grid-cols-1/);
    expect(list.className).toMatch(/sm:grid-cols-2/);
    expect(card.querySelector("[aria-hidden]")).toBeNull();
    expect(card).toHaveClass("shell-box");
    expect(card.className).not.toMatch(/border-line/);

    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute(
      "href",
      "/blog/translating-financial-markets-to-sports-betting",
    );
    expect(links[1]).toHaveAttribute(
      "href",
      "/blog/how-much-is-a-hot-last-five-worth",
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});
