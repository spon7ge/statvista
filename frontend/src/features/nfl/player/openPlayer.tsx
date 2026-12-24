import { createContext, useContext, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { playerSlug } from "@/features/nfl/playerSlug";

const NflPlayerLinksContext = createContext(false);

export function NflOpenPlayerProvider({ children }: { children: ReactNode }) {
  return (
    <NflPlayerLinksContext.Provider value={true}>
      {children}
    </NflPlayerLinksContext.Provider>
  );
}

export function useNflPlayerLinks(): boolean {
  return useContext(NflPlayerLinksContext);
}

const LINK_CLASS =
  "truncate text-left font-medium text-c3 no-underline hover:text-c4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4";

function profileHref(name: string, fullName?: string): string | null {
  const slug = playerSlug(fullName ?? name);
  if (!slug) return null;
  return `/nfl/players/${slug}`;
}

export function NflPlayerNameButton({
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
  const links = useContext(NflPlayerLinksContext);
  const href = links ? profileHref(name, fullName) : null;
  if (href) {
    return (
      <Link to={href} data-testid={testId} className={LINK_CLASS}>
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

/** Plain names on shared cards become NFL profile links only when the provider is present. */
export function NflPlayerNameText({
  name,
  fullName,
  className,
  title,
}: {
  name: string;
  fullName?: string;
  className?: string;
  title?: string;
}) {
  const links = useContext(NflPlayerLinksContext);
  const href = links ? profileHref(name, fullName) : null;
  if (!href) {
    return (
      <span className={className} title={title}>
        {name}
      </span>
    );
  }
  return (
    <Link
      to={href}
      title={title}
      className={`${className ?? ""} no-underline hover:text-c4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4`}
    >
      {name}
    </Link>
  );
}

export { playerSlug };
