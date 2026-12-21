import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { NbaPropPicksFilters } from "./NbaPropPicksFilters";

const books = [
  { value: "draftkings", label: "DraftKings" },
  { value: "prizepicks", label: "PrizePicks" },
];

describe("NbaPropPicksFilters", () => {
  it("keeps Over and Under as the default side options", async () => {
    const user = userEvent.setup();
    render(
      <NbaPropPicksFilters
        query=""
        onQueryChange={vi.fn()}
        onClear={vi.fn()}
        selectedSides={new Set()}
        onSidesChange={vi.fn()}
        books={books}
        selectedBooks={new Set(["prizepicks"])}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Over/Under" }));
    const list = screen.getByRole("listbox", { name: "Over/Under" });
    expect(within(list).getByRole("option", { name: "Over" })).toBeInTheDocument();
    expect(within(list).getByRole("option", { name: "Under" })).toBeInTheDocument();
    expect(within(list).queryByRole("option", { name: "Win" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Clear filters" })).not.toBeInTheDocument();
  });

  it("shows tennis side options and treats DraftKings as the default book", async () => {
    const user = userEvent.setup();
    render(
      <NbaPropPicksFilters
        query=""
        onQueryChange={vi.fn()}
        onClear={vi.fn()}
        selectedSides={new Set()}
        onSidesChange={vi.fn()}
        books={books}
        selectedBooks={new Set(["draftkings"])}
        sideOptions={[
          { value: "win", label: "Win" },
          { value: "cover", label: "Cover" },
          { value: "over", label: "Over" },
          { value: "under", label: "Under" },
        ]}
        defaultBook="draftkings"
      />,
    );

    expect(screen.queryByRole("button", { name: "Clear filters" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Over/Under" }));
    const list = screen.getByRole("listbox", { name: "Over/Under" });
    expect(within(list).getByRole("option", { name: "Win" })).toBeInTheDocument();
    expect(within(list).getByRole("option", { name: "Cover" })).toBeInTheDocument();
    expect(within(list).getByRole("option", { name: "Over" })).toBeInTheDocument();
    expect(within(list).getByRole("option", { name: "Under" })).toBeInTheDocument();
  });
});
