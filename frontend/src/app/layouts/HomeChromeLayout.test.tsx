import { describe, expect, it, vi } from "vitest";
import { type ReactNode } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HomeChromeLayout } from "./HomeChromeLayout";

vi.mock("@/features/home/lib/prefetchPropsBoard", () => ({
  prefetchPropsBoard: vi.fn(),
}));

function renderChrome(ui: ReactNode, path: string) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        {ui}
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("HomeChromeLayout", () => {
  it("renders sidebar and footer without a live ticker", () => {
    renderChrome(
      <Routes>
        <Route element={<HomeChromeLayout />}>
          <Route path="/" element={<div>home</div>} />
        </Route>
      </Routes>,
      "/",
    );
    expect(screen.getByText("home")).toBeInTheDocument();
    expect(screen.queryByText("No live games")).not.toBeInTheDocument();
    expect(screen.queryByText("Today")).not.toBeInTheDocument();
    expect(
      screen.getByText("© Copyright 2026 statvista. All Rights Reserved."),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/informational and entertainment purposes only/i),
    ).not.toBeInTheDocument();
  });

  it("puts a primary sidebar beside the page, not HomeNav", () => {
    const { container } = renderChrome(
      <Routes>
        <Route element={<HomeChromeLayout />}>
          <Route path="/" element={<div>home</div>} />
        </Route>
      </Routes>,
      "/",
    );
    expect(
      screen.getByRole("navigation", { name: "Primary" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Games" })).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Simulations" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Home" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /^leagues$/i }),
    ).not.toBeInTheDocument();

    const sidebar = screen.getByRole("navigation", { name: "Primary" }).closest(
      "aside",
    );
    expect(sidebar).toHaveClass("site-aside", "sticky", "top-0", "self-start");
    expect(sidebar).not.toHaveClass("border-r");
    expect(sidebar?.querySelector(".sidebar")).toBeTruthy();
    expect(
      sidebar?.querySelector(".sidebar .nav-scroll .nav-panel"),
    ).toBeTruthy();
    const root = container.firstElementChild;
    expect(root).toHaveClass("shell");
  });

  it("opens a mobile drawer from the hamburger and closes on Escape", async () => {
    const user = userEvent.setup();
    renderChrome(
      <Routes>
        <Route element={<HomeChromeLayout />}>
          <Route path="/wnba/matchups" element={<div>matchups</div>} />
        </Route>
      </Routes>,
      "/wnba/matchups",
    );

    const bar = screen.getByRole("banner");
    expect(bar).toHaveClass("site-header", "sticky", "top-0");
    expect(
      within(bar).queryByRole("link", { name: "statvista" }),
    ).not.toBeInTheDocument();

    const open = screen.getByRole("button", { name: "Open menu" });
    expect(open).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByLabelText("Close menu")).not.toBeInTheDocument();

    await user.click(open);
    expect(open).toHaveAttribute("aria-expanded", "true");
    const drawer = document.getElementById("app-sidebar-drawer");
    expect(drawer).toBeTruthy();
    expect(within(drawer!).getByRole("link", { name: "Games" })).toBeInTheDocument();
    expect(
      within(drawer!).getByRole("link", { name: "Simulations" }),
    ).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.queryByLabelText("Close menu")).not.toBeInTheDocument();
    expect(open).toHaveAttribute("aria-expanded", "false");
  });

  it.each(["/", "/nba/matchups", "/nba/prop_picks", "/about"])(
    "keeps a 300px background rail on the right of %s",
    (path) => {
      const { container } = renderChrome(
        <Routes>
          <Route element={<HomeChromeLayout />}>
            <Route path="/" element={<div>home</div>} />
            <Route path="/nba/matchups" element={<div>games</div>} />
            <Route path="/nba/prop_picks" element={<div>props</div>} />
            <Route path="/about" element={<div>about</div>} />
          </Route>
        </Routes>,
        path,
      );

      const rails = container.querySelectorAll("[data-right-column]");
      expect(rails).toHaveLength(1);
      const rail = rails[0] as HTMLElement;
      expect(rail).toHaveClass(
        "sticky",
        "top-0",
        "hidden",
        "h-dvh",
        "w-[300px]",
        "shrink-0",
        "bg-c1",
        "md:block",
      );
      const main = container.querySelector("main");
      expect(main).toBeTruthy();
      expect(
        main!.compareDocumentPosition(rail) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      expect(container.querySelector(".site-column")).toHaveClass(
        "min-w-0",
        "overflow-x-clip",
      );
    },
  );

  it("lets Simulations use the right rail so four game cards keep their length", () => {
    const { container } = renderChrome(
      <Routes>
        <Route element={<HomeChromeLayout />}>
          <Route path="/simulations" element={<div>simulations</div>} />
        </Route>
      </Routes>,
      "/simulations",
    );

    expect(container.querySelectorAll("[data-right-column]")).toHaveLength(0);
  });

  it("closes the drawer after navigating a sidebar link", async () => {
    const user = userEvent.setup();
    renderChrome(
      <Routes>
        <Route element={<HomeChromeLayout />}>
          <Route path="/" element={<div>home</div>} />
          <Route path="/mlb/matchups" element={<div>matchups</div>} />
        </Route>
      </Routes>,
      "/",
    );
    await user.click(screen.getByRole("button", { name: "Open menu" }));
    const drawer = document.getElementById("app-sidebar-drawer");
    await user.click(within(drawer!).getByRole("link", { name: "Games" }));
    expect(screen.queryByLabelText("Close menu")).not.toBeInTheDocument();
    expect(screen.getByText("matchups")).toBeInTheDocument();
  });
});
