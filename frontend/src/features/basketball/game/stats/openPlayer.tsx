import { createContext, useContext, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { playerSlug } from "@/features/nba/playerSlug";

const NbaPlayerLinksContext = createContext(false);

export function OpenPlayerProvider({ children }: { children: ReactNode }) {
  return (
    <NbaPlayerLinksContext.Provider value={true}>
      {children}
    </NbaPlayerLinksContext.Provider>
  );
}

const LINK_CLASS =
  "truncate text-left font-medium text-c3 no-underline hover:text-c4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4";

export function PlayerNameButton({
  name,
  fullName,
  testId,
}: {
  name: string;
  extra?: {
    stat?: string;
    line?: number | null;
    opponent?: string;
    side?: string;
  };
  fullName?: string;
  testId?: string;
}) {
  const links = useContext(NbaPlayerLinksContext);
  if (links) {
    return (
      <Link
        to={`/nba/players/${playerSlug(fullName ?? name)}`}
        data-testid={testId}
        className={LINK_CLASS}
      >
        {name}
      </Link>
    );
  }
  return (
    <button
      type="button"
      data-testid={testId}
      className="truncate text-left font-medium text-c3"
    >
      {name}
    </button>
  );
}

/** Plain names on shared cards become NBA profile links only when the provider is present. */
export function PlayerNameText({
  name,
  fullName,
  className,
  title,
  hoverClassName,
  focusClassName,
}: {
  name: string;
  fullName?: string;
  className?: string;
  title?: string;
  hoverClassName?: string;
  focusClassName?: string;
}) {
  const links = useContext(NbaPlayerLinksContext);
  if (!links) {
    return (
      <span className={className} title={title}>
        {name}
      </span>
    );
  }
  return (
    <Link
      to={`/nba/players/${playerSlug(fullName ?? name)}`}
      title={title}
      className={`${className ?? ""} no-underline ${hoverClassName ?? "hover:text-c4"} focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 ${focusClassName ?? "focus-visible:outline-c4"}`}
    >
      {name}
    </Link>
  );
}

export { playerSlug };
