import betMgmIcon from "@/assets/betmgm-icon.svg?raw";
import betRiversIcon from "@/assets/betrivers-icon.svg?raw";
import bovadaIcon from "@/assets/bovada-odds-icon.svg?raw";
import caesarsIcon from "@/assets/caesars-icon.svg?raw";
import draftKingsIcon from "@/assets/draftkings-odds-icon.svg?raw";
import fanDuelIcon from "@/assets/fanduel-odds-icon.svg?raw";
import fanaticsIcon from "@/assets/fanatics-icon.svg?raw";
import fliffIcon from "@/assets/fliff-icon.svg?raw";
import hardrockIcon from "@/assets/hardrock-icon.svg?raw";
import theScoreIcon from "@/assets/thescore-icon.svg?raw";
import kalshiIcon from "@/assets/kalshi-odds-icon.svg?raw";
import novigIcon from "@/assets/novig-odds-icon.svg?raw";
import pinnacleIcon from "@/assets/pinnacle-icon.svg?raw";
import polymarketIcon from "@/assets/polymarket-odds-icon.svg?raw";
import prizePicksIcon from "@/assets/prizepicks-odds-icon.svg?raw";
import prophetXIcon from "@/assets/prophetx-odds-icon.svg?raw";
import underdogIcon from "@/assets/underdog-odds-icon.svg?raw";

/** Books with a mark. Others stay text until an icon is added. */
const BOOK_ICONS: Record<string, string> = {
  betmgm: betMgmIcon,
  betrivers: betRiversIcon,
  bovada: bovadaIcon,
  caesars: caesarsIcon,
  draftkings: draftKingsIcon,
  fanatics: fanaticsIcon,
  fliff: fliffIcon,
  hardrock: hardrockIcon,
  thescore: theScoreIcon,
  fanduel: fanDuelIcon,
  kalshi: kalshiIcon,
  novig: novigIcon,
  pinnacle: pinnacleIcon,
  polymarket: polymarketIcon,
  prizepicks: prizePicksIcon,
  prophetx: prophetXIcon,
  underdog: underdogIcon,
};

type Props = {
  sportsbook: string;
  label: string;
  testId?: string;
  className?: string;
};

export function OddsBookmakerLabel({
  sportsbook,
  label,
  testId,
  className,
}: Props) {
  const icon = BOOK_ICONS[sportsbook.trim().toLowerCase()];

  return (
    <span
      data-testid={testId}
      className={
        className ??
        "flex items-center justify-start gap-1.5 text-left text-sm font-bold text-c3"
      }
    >
      {icon ? (
        <span
          className="inline-flex size-5 shrink-0 text-c3 [&_svg]:block [&_svg]:size-5"
          aria-hidden="true"
          dangerouslySetInnerHTML={{ __html: icon }}
        />
      ) : null}
      {label}
    </span>
  );
}
