import { describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { render, screen } from "@testing-library/react";
import { getPost } from "./posts";
import { BlogPost } from "./BlogPost";

describe("BlogPost", () => {
  it("renders headings, images, and the closing note", () => {
    const post = getPost("how-much-is-a-hot-last-five-worth")!;
    render(
      <MemoryRouter>
        <BlogPost post={post} />
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("heading", { level: 1, name: post.title }),
    ).toBeInTheDocument();
    expect(screen.getByText("Prop Research")).toBeInTheDocument();
    expect(screen.getByText(post.excerpt)).toBeInTheDocument();
    expect(screen.getByText(post.topics)).toBeInTheDocument();
    expect(screen.getByText("Dec 23, 2026")).toBeInTheDocument();
    const readTime = screen.getByText("6 min read");
    expect(readTime.className).toMatch(/rounded-full/);
    expect(readTime.className).toMatch(/bg-\[var\(--white\)\]/);
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(7);
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(6);
    for (const image of images) {
      expect(image).toHaveAttribute("src");
      expect(image.getAttribute("alt")).toBeTruthy();
    }
    expect(images[0]).toHaveAttribute("loading", "eager");
    expect(images[1]).toHaveAttribute("loading", "lazy");
    expect(screen.getByText(/not betting advice/i)).toBeInTheDocument();
    expect(screen.queryByText("LINES")).not.toBeInTheDocument();
    expect(document.querySelector("[aria-hidden]")).toBeNull();
    expect(screen.getByRole("link", { name: /back to blog/i })).toHaveAttribute(
      "href",
      "/blog",
    );
    expect(screen.getByRole("article").className).toMatch(/blog-content/);
  });

  it("renders the markets post with its translation table", () => {
    const post = getPost("translating-financial-markets-to-sports-betting")!;
    render(
      <MemoryRouter>
        <BlogPost post={post} />
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("heading", { level: 1, name: post.title }),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(9);
    expect(screen.getAllByRole("img")).toHaveLength(5);
    expect(screen.getAllByRole("columnheader")).toHaveLength(2);
    expect(screen.getAllByRole("rowheader")).toHaveLength(11);
    expect(
      screen.getByRole("row", {
        name: "Fair value True fair odds and lines",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(/not betting advice/i)).toBeInTheDocument();
  });
});
