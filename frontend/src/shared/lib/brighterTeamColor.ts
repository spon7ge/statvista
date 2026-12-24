/** Relative luminance 0–1 (WCAG) for comparing two team colors. */
function relativeLuminance(hex: string): number | null {
  const raw = hex.replace("#", "").trim();
  if (!/^[0-9a-fA-F]{6}$/.test(raw)) return null;
  const channel = (offset: number) => {
    const value = parseInt(raw.slice(offset, offset + 2), 16) / 255;
    return value <= 0.03928
      ? value / 12.92
      : ((value + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(0) + 0.7152 * channel(2) + 0.0722 * channel(4);
}

function isWhite(hex: string): boolean {
  const raw = hex.replace("#", "").trim().toLowerCase();
  return raw === "fff" || raw === "ffffff";
}

function brighterOf(primary: string, alternate: string): string {
  const primaryLuminance = relativeLuminance(primary);
  const alternateLuminance = relativeLuminance(alternate);
  if (alternateLuminance == null) return primary;
  if (primaryLuminance == null) return alternate;
  return alternateLuminance > primaryLuminance ? alternate : primary;
}

/** Prefer the brighter of a team's two colors so marks stay visible on dark gray. */
export function brighterTeamColor(
  primary: string,
  alternate?: string | null,
): string {
  if (!alternate) return primary;
  const picked = brighterOf(primary, alternate);
  if (!isWhite(picked)) return picked;
  const next = picked === alternate ? primary : alternate;
  return isWhite(next) ? picked : next;
}
