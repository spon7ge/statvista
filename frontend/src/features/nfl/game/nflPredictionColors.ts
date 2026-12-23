export type PredictionTeamColors = {
  color: string;
  alternateColor: string | null;
};

export type PredictionLineColors = {
  awayStroke: string;
  homeStroke: string;
  homeDashed: boolean;
};

const MIN_STROKE_LUMINANCE = 0.15;
const MIN_STROKE_DELTA_E = 10;

/** Relative luminance 0–1 (WCAG), matching the existing play-feed helper. */
function relativeLuminance(hex: string): number {
  const rgb = parseHex(hex);
  if (!rgb) return 0;
  const channel = (value: number) => {
    const scaled = value / 255;
    return scaled <= 0.03928
      ? scaled / 12.92
      : ((scaled + 0.055) / 1.055) ** 2.4;
  };
  return (
    0.2126 * channel(rgb.r) + 0.7152 * channel(rgb.g) + 0.0722 * channel(rgb.b)
  );
}

function parseHex(hex: string): { r: number; g: number; b: number } | null {
  const raw = hex.replace("#", "").trim();
  if (!/^[0-9a-fA-F]{6}$/.test(raw)) return null;
  return {
    r: Number.parseInt(raw.slice(0, 2), 16),
    g: Number.parseInt(raw.slice(2, 4), 16),
    b: Number.parseInt(raw.slice(4, 6), 16),
  };
}

function toHex(r: number, g: number, b: number): string {
  return `#${[r, g, b].map((channel) => channel.toString(16).padStart(2, "0")).join("")}`;
}

/** Mix toward white in 1% steps until relative luminance reaches 0.15. */
function lightenStroke(hex: string): string {
  const rgb = parseHex(hex);
  if (!rgb) return hex;
  if (relativeLuminance(hex) >= MIN_STROKE_LUMINANCE) {
    return toHex(rgb.r, rgb.g, rgb.b);
  }
  for (let step = 1; step <= 100; step += 1) {
    const mix = step / 100;
    const mixed = {
      r: Math.round(rgb.r + (255 - rgb.r) * mix),
      g: Math.round(rgb.g + (255 - rgb.g) * mix),
      b: Math.round(rgb.b + (255 - rgb.b) * mix),
    };
    const next = toHex(mixed.r, mixed.g, mixed.b);
    if (relativeLuminance(next) >= MIN_STROKE_LUMINANCE) return next;
  }
  return "#ffffff";
}

function srgbChannelToLinear(value: number): number {
  const scaled = value / 255;
  return scaled <= 0.04045
    ? scaled / 12.92
    : ((scaled + 0.055) / 1.055) ** 2.4;
}

function rgbToLab(hex: string): { L: number; a: number; b: number } {
  const rgb = parseHex(hex) ?? { r: 0, g: 0, b: 0 };
  const r = srgbChannelToLinear(rgb.r);
  const g = srgbChannelToLinear(rgb.g);
  const b = srgbChannelToLinear(rgb.b);
  const x = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / 0.95047;
  const y = r * 0.2126729 + g * 0.7151522 + b * 0.072175;
  const z = (r * 0.0193339 + g * 0.119192 + b * 0.9503041) / 1.08883;
  const pivot = (t: number) =>
    t > 0.008856 ? t ** (1 / 3) : 7.787 * t + 16 / 116;
  const fx = pivot(x);
  const fy = pivot(y);
  const fz = pivot(z);
  return { L: 116 * fy - 16, a: 500 * (fx - fy), b: 200 * (fy - fz) };
}

function hueDegrees(a: number, b: number): number {
  if (a === 0 && b === 0) return 0;
  const hue = (Math.atan2(b, a) * 180) / Math.PI;
  return hue >= 0 ? hue : hue + 360;
}

/** CIEDE2000 color difference with kL = kC = kH = 1. */
function ciede2000(hex1: string, hex2: string): number {
  const lab1 = rgbToLab(hex1);
  const lab2 = rgbToLab(hex2);
  const C1 = Math.hypot(lab1.a, lab1.b);
  const C2 = Math.hypot(lab2.a, lab2.b);
  const Cab = (C1 + C2) / 2;
  const Cab7 = Cab ** 7;
  const G = 0.5 * (1 - Math.sqrt(Cab7 / (Cab7 + 25 ** 7)));
  const a1p = (1 + G) * lab1.a;
  const a2p = (1 + G) * lab2.a;
  const C1p = Math.hypot(a1p, lab1.b);
  const C2p = Math.hypot(a2p, lab2.b);
  const h1p = hueDegrees(a1p, lab1.b);
  const h2p = hueDegrees(a2p, lab2.b);

  const dLp = lab2.L - lab1.L;
  const dCp = C2p - C1p;
  let dhp = 0;
  if (C1p * C2p !== 0) {
    dhp = h2p - h1p;
    if (dhp > 180) dhp -= 360;
    else if (dhp < -180) dhp += 360;
  }
  const dHp = 2 * Math.sqrt(C1p * C2p) * Math.sin((dhp * Math.PI) / 360);

  const Lbp = (lab1.L + lab2.L) / 2;
  const Cbp = (C1p + C2p) / 2;
  let hbp = h1p + h2p;
  if (C1p * C2p !== 0) {
    if (Math.abs(h1p - h2p) <= 180) hbp = (h1p + h2p) / 2;
    else if (h1p + h2p < 360) hbp = (h1p + h2p + 360) / 2;
    else hbp = (h1p + h2p - 360) / 2;
  }

  const T =
    1 -
    0.17 * Math.cos(((hbp - 30) * Math.PI) / 180) +
    0.24 * Math.cos((2 * hbp * Math.PI) / 180) +
    0.32 * Math.cos(((3 * hbp + 6) * Math.PI) / 180) -
    0.2 * Math.cos(((4 * hbp - 63) * Math.PI) / 180);
  const dTheta = 30 * Math.exp(-(((hbp - 275) / 25) ** 2));
  const Cbp7 = Cbp ** 7;
  const RC = 2 * Math.sqrt(Cbp7 / (Cbp7 + 25 ** 7));
  const SL = 1 + (0.015 * (Lbp - 50) ** 2) / Math.sqrt(20 + (Lbp - 50) ** 2);
  const SC = 1 + 0.045 * Cbp;
  const SH = 1 + 0.015 * Cbp * T;
  const RT = -Math.sin((2 * dTheta * Math.PI) / 180) * RC;

  return Math.sqrt(
    dLp ** 2 / SL ** 2 +
      dCp ** 2 / SC ** 2 +
      dHp ** 2 / SH ** 2 +
      RT * (dCp / SC) * (dHp / SH),
  );
}

function pairIsDistinct(awayStroke: string, homeStroke: string): boolean {
  return ciede2000(awayStroke, homeStroke) >= MIN_STROKE_DELTA_E;
}

function preferredStroke(team: PredictionTeamColors): string {
  if (
    relativeLuminance(team.color) < MIN_STROKE_LUMINANCE &&
    team.alternateColor &&
    relativeLuminance(team.alternateColor) >= MIN_STROKE_LUMINANCE
  ) {
    return lightenStroke(team.alternateColor);
  }
  return lightenStroke(team.color);
}

export function predictionLineColors(input: {
  away: PredictionTeamColors;
  home: PredictionTeamColors;
}): PredictionLineColors {
  const awayPrimary = preferredStroke(input.away);
  const homePrimary = preferredStroke(input.home);

  if (pairIsDistinct(awayPrimary, homePrimary)) {
    return {
      awayStroke: awayPrimary,
      homeStroke: homePrimary,
      homeDashed: false,
    };
  }

  if (input.home.alternateColor) {
    const homeAlternate = lightenStroke(input.home.alternateColor);
    if (pairIsDistinct(awayPrimary, homeAlternate)) {
      return {
        awayStroke: awayPrimary,
        homeStroke: homeAlternate,
        homeDashed: false,
      };
    }
  }

  if (input.away.alternateColor) {
    const awayAlternate = lightenStroke(input.away.alternateColor);
    if (pairIsDistinct(awayAlternate, homePrimary)) {
      return {
        awayStroke: awayAlternate,
        homeStroke: homePrimary,
        homeDashed: false,
      };
    }
  }

  return {
    awayStroke: awayPrimary,
    homeStroke: homePrimary,
    homeDashed: true,
  };
}
