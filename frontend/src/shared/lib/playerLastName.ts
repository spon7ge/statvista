const GENERATION_SUFFIXES = new Set(["jr", "sr", "ii", "iii", "iv", "v"]);

function isGenerationSuffix(part: string): boolean {
  return GENERATION_SUFFIXES.has(part.replace(/\.$/, "").toLowerCase());
}

/** Last name for compact cards, dropping Jr., III, and similar suffixes. */
export function playerLastName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  while (parts.length > 1 && isGenerationSuffix(parts[parts.length - 1]!)) {
    parts.pop();
  }
  return parts[parts.length - 1] ?? name;
}

export function displayLastName(
  lastName: string,
  fullName?: string | null,
): string {
  const source = fullName?.trim() || lastName;
  return playerLastName(source);
}
