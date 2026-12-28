import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { SimulationsPage } from "./SimulationsPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it.each(["/simulations", "/simulations?game=401810001"])(
  "shows coming soon at %s without fetching data",
  (path) => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(
      <MemoryRouter initialEntries={[path]}>
        <SimulationsPage />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole("heading", { level: 1, name: "Simulations" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Coming soon")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  },
);
