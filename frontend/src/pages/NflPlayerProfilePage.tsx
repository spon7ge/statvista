import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { formatAmericanOdds } from "@/features/basketball/lib/wnbaOddsBoard";
import { bookDisplayName } from "@/features/basketball/lib/wnbaBookLabels";
import { NFL_GAME_WRAP } from "@/features/nfl/game/nflGameLayout";
import { useNflPlayerProfile } from "@/features/nfl/hooks/useNflPlayerProfile";
import { useNflPropBoard } from "@/features/nfl/hooks/useNflPropBoard";
import { NBA_BOOK_CHIP_ORDER } from "@/features/nba/league/sortNbaPropBoard";
import { gamesNflTeamColor } from "@/features/nfl/league/nflTeamColors";
import { brighterTeamColor } from "@/shared/lib/brighterTeamColor";
import { nflTeamLogoUrl } from "@/features/nfl/league/nflTeamLogos";
import { nflTeamName } from "@/features/nfl/league/nflTeamNames";
import {
  advancedTableStatCells,
  formatNflStat,
  hasCountingStats,
  headerStatCells,
  headerStatValue,
  lastFiveStatCells,
  overviewStatCells,
  sampleValue,
  tableStatCells,
  type NflHeaderStat,
  type NflStatCell,
} from "@/features/nfl/player/nflPlayerStats";
import {
  groupPlayerPropLines,
  type PlayerPropLine,
} from "@/features/nfl/player/nflPlayerProps";
import {
  dash,
  formatBioDate,
  formatGameDate,
  formatLogDate,
  oneDecimal,
} from "@/features/nba/player/nbaPlayerDates";
import type { ApiNflPlayerProfile } from "@/shared/lib/api";
import { excludeStartedPropRows, usePregameNow } from "@/shared/lib/pregameProps";
import { IconChevron } from "@/shared/ui/Icons";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import { PlayerStatsHeader, type PlayerStatsView } from "@/shared/ui/PlayerStatsHeader";

const PAGE_SHELL = `w-full overflow-x-clip py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const COLUMN = `${NFL_GAME_WRAP} mx-auto w-full max-w-[860px]`;
const STAT_GRID =
  "grid grid-cols-5 gap-[13px] px-0 py-[13px] text-center";

type Profile = ApiNflPlayerProfile;
type Game = Profile["games"][number];
type SeasonLine = Profile["seasons"][number];
type SplitGroup = Profile["splits"][number];
type ProfileTab = "overview" | "recents" | "stats" | "splits";
const LAST_FIVE = 5;
type HeaderSample = NonNullable<Profile["season"]> | NonNullable<Profile["career"]>;

function round1(value: number): number {
  return Number(value.toFixed(1));
}

function headerStatPlan(profile: Profile): {
  sample: HeaderSample;
  caption: string;
  compareCareer: boolean;
} | null {
  if (headerStatCells(profile.position_group).length === 0) return null;
  const rookie = profile.bio?.experience_years === 0;
  if (profile.season) {
    const compareCareer = Boolean(profile.career) && !rookie;
    return {
      sample: profile.season,
      caption: compareCareer ? "This season vs career" : "This season",
      compareCareer,
    };
  }
  if (profile.career) {
    return { sample: profile.career, caption: "Career", compareCareer: false };
  }
  return null;
}

function headerPositionLine(bio: Profile["bio"]): string | null {
  if (!bio) return null;
  const parts = [
    bio.position || null,
    bio.jersey ? `#${bio.jersey}` : null,
  ].filter((part): part is string => Boolean(part));
  return parts.length > 0 ? parts.join(" · ") : null;
}

function HeaderStatBoxes({
  profile,
  ink,
}: {
  profile: Profile;
  ink: string;
}) {
  const plan = headerStatPlan(profile);
  if (!plan) return null;
  return (
    <div className="relative z-10 order-3 col-span-full w-full border-t border-line p-[13px] @min-[800px]/game:col-span-1 @min-[800px]/game:col-start-3 @min-[800px]/game:row-start-1 @min-[800px]/game:mr-[13px] @min-[800px]/game:w-[324px] @min-[800px]/game:shrink-0 @min-[800px]/game:self-center @min-[800px]/game:border-t-0 @min-[800px]/game:p-0">
      <div className="flex gap-[9px]">
        {headerStatCells(profile.position_group).map((stat) => (
          <HeaderStatBox
            key={stat.key}
            stat={stat}
            value={headerStatValue(plan.sample, stat)}
            career={
              plan.compareCareer ? headerStatValue(profile.career, stat) : undefined
            }
            compareCareer={plan.compareCareer}
          />
        ))}
      </div>
      <p className={`mt-[8px] text-center text-[14px] opacity-80 ${ink}`}>
        {plan.caption}
      </p>
    </div>
  );
}

function HeaderStatBox({
  stat,
  value,
  career,
  compareCareer,
}: {
  stat: NflHeaderStat;
  value: number | null | undefined;
  career: number | null | undefined;
  compareCareer: boolean;
}) {
  const shown = oneDecimal(value);
  const canCompare =
    compareCareer &&
    value != null &&
    career != null &&
    !Number.isNaN(value) &&
    !Number.isNaN(career);
  const delta = canCompare ? round1(round1(value) - round1(career)) : null;
  const ariaLabel =
    value == null || Number.isNaN(value)
      ? `${stat.spoken} unavailable`
      : delta == null
        ? `${shown} ${stat.spoken}`
        : delta > 0
          ? `${shown} ${stat.spoken}, up ${oneDecimal(delta)} from career`
          : delta < 0
            ? `${shown} ${stat.spoken}, down ${oneDecimal(Math.abs(delta))} from career`
            : `${shown} ${stat.spoken}, unchanged from career`;
  return (
    <div
      aria-label={ariaLabel}
      className="min-w-0 flex-1 rounded-[12px] bg-c2 px-[6px] py-[9px] text-center text-c3"
    >
      <div aria-hidden="true">
        <div className="text-[14px] opacity-80">{stat.label}</div>
        <div className="text-[26px] font-semibold tabular-nums">{shown}</div>
        {delta != null ? (
          <div
            className={`text-[14px] tabular-nums ${
              delta > 0
                ? "text-emerald-300"
                : delta < 0
                  ? "text-rose-300"
                  : "text-c3"
            }`}
          >
            {delta > 0 ? (
              <>
                <span aria-hidden="true">▲</span>
                {` ${oneDecimal(delta)}`}
              </>
            ) : delta < 0 ? (
              <>
                <span aria-hidden="true">▼</span>
                {` ${oneDecimal(Math.abs(delta))}`}
              </>
            ) : (
              "0.0"
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}

function seasonEmptyCopy(profile: Profile): string {
  return hasCountingStats(profile.position_group)
    ? "No games this season"
    : "Season stats unavailable";
}

function BackLink() {
  const navigate = useNavigate();
  return (
    <Link
      to="/nfl/matchups"
      onClick={(event) => {
        if (window.history.length > 1) {
          event.preventDefault();
          navigate(-1);
        }
      }}
      className="inline-flex items-center gap-1 text-[18px] font-medium text-c3 no-underline transition-colors hover:text-c4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4"
    >
      ← Back
    </Link>
  );
}

function Headshot({
  name,
  url,
  className,
}: {
  name: string;
  url: string | null;
  className: string;
}) {
  const [failed, setFailed] = useState(false);
  const initial = (name.trim()[0] ?? "?").toUpperCase();
  if (url && !failed) {
    return (
      <img
        src={url}
        alt=""
        className={className}
        onError={() => setFailed(true)}
      />
    );
  }
  return (
    <span className={`flex items-end justify-center ${className}`}>
      <span className="flex size-14 items-center justify-center rounded-full bg-c2 text-[18px] font-semibold text-c3">
        {initial}
      </span>
    </span>
  );
}

function StatCell({
  value,
  label,
  ink,
}: {
  value: string;
  label: string;
  ink: string;
}) {
  return (
    <div className="min-w-0 text-center">
      <div className={`text-[18px] tabular-nums ${ink}`}>{value}</div>
      <div className={`text-[14px] ${ink} opacity-80`}>{label}</div>
    </div>
  );
}

function StatCells({
  cells,
  sample,
  ink,
  wholeNumbers,
}: {
  cells: NflStatCell[];
  sample: Record<string, unknown> | null;
  ink: string;
  wholeNumbers?: boolean;
}) {
  return (
    <>
      {cells.map((cell) => (
        <StatCell
          key={`${cell.key}-${cell.label}`}
          value={formatNflStat(sampleValue(sample, cell.key), cell.kind, wholeNumbers)}
          label={cell.label}
          ink={ink}
        />
      ))}
    </>
  );
}

function AveragesCard({
  title,
  sample,
  cells,
  empty,
  teamColor,
}: {
  title: string;
  sample: Record<string, unknown> | null;
  cells: NflStatCell[];
  empty: string;
  teamColor?: string;
}) {
  const ink = teamColor ? slabInk(teamColor) : "text-c3";
  const showStats = sample != null && cells.length > 0;
  return (
    <section
      className={`overflow-clip rounded-[16px] border border-line px-[13px] py-[9px] ${
        teamColor ? "" : "bg-c2"
      }`}
      style={teamColor ? { backgroundColor: teamColor } : undefined}
    >
      <h2
        className={`font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal ${ink}`}
      >
        {title}
      </h2>
      {showStats ? (
        <div className={STAT_GRID}>
          <StatCells cells={cells} sample={sample} ink={ink} />
        </div>
      ) : (
        <p className={`py-[13px] text-[18px] ${ink}`}>{empty}</p>
      )}
    </section>
  );
}

function scoreText(game: Game): string {
  if (!game.wl) return "—";
  if (game.team_score == null || game.opp_score == null) return game.wl;
  return `${game.wl} ${game.team_score}-${game.opp_score}`;
}

function ProfileTabs({
  tab,
  onSelect,
}: {
  tab: ProfileTab;
  onSelect: (tab: ProfileTab) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="Player profile"
      className="flex items-center justify-center gap-1 border-b border-line"
    >
      {(
        [
          ["overview", "Overview"],
          ["recents", "Recents"],
          ["stats", "Stats"],
          ["splits", "Splits"],
        ] as const
      ).map(([id, label]) => (
        <button
          key={id}
          type="button"
          role="tab"
          aria-selected={tab === id}
          className={`border-b-2 px-5 py-2 text-[18px] font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4 ${
            tab === id
              ? "border-c4 text-c3"
              : "border-transparent text-c3 hover:text-c4"
          }`}
          onClick={() => onSelect(id)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

function advancedNflValue(row: SeasonLine, key: string): number | null | undefined {
  const advanced = row.advanced;
  if (!advanced || !(key in advanced)) return null;
  return advanced[key as keyof typeof advanced];
}

function SeasonStats({
  seasons,
  group,
}: {
  seasons: SeasonLine[];
  group: string;
}) {
  const [view, setView] = useState<PlayerStatsView>("basic");
  if (seasons.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <PlayerStatsHeader view={view} onChange={setView} centered padded={false} />
        <p className="py-[13px] text-[18px] text-c3">Season stats unavailable</p>
      </section>
    );
  }
  const statColumns: Array<NflStatCell & { description?: string }> =
    view === "advanced" ? advancedTableStatCells(group) : tableStatCells(group, seasons);
  const columns: Array<[string, string, NflStatCell["kind"] | "text", string?]> = [
    ["label", "Season", "text"],
    ["team_abbrev", "Team", "text"],
    ["gp", "GP", "count"],
    ...statColumns.map(
      (cell) =>
        [cell.key, cell.label, cell.kind, cell.description] as [
          string,
          string,
          NflStatCell["kind"],
          string?,
        ],
    ),
  ];
  const advancedUnavailable =
    view === "advanced" &&
    seasons.every((row) =>
      statColumns.every((cell) => advancedNflValue(row, cell.key) == null),
    );
  return (
    <section className="overflow-clip rounded-[16px] border border-line bg-c2">
      <PlayerStatsHeader view={view} onChange={setView} centered />
      {advancedUnavailable ? (
        <p className="px-[13px] py-[13px] text-[18px] text-c3">Advanced stats unavailable</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] border-collapse text-center text-[18px] text-c3">
            <thead>
              <tr className="border-b border-line">
                {columns.map(([key, label, , description]) => (
                  <th
                    key={`${key}-${label}`}
                    scope="col"
                    title={description}
                    className="px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {seasons.map((row) => (
                <tr key={`${row.label}-${row.team_abbrev ?? ""}`} className="border-b border-line last:border-b-0">
                  {columns.map(([key, label, kind]) => (
                    <td
                      key={`${key}-${label}`}
                      className={`px-[9px] py-[9px] tabular-nums ${
                        key === "label" || key === "team_abbrev" ? "whitespace-nowrap" : ""
                      }`}
                    >
                      {kind === "text"
                        ? dash(row[key as "label" | "team_abbrev"])
                        : formatNflStat(
                            view === "advanced" && key !== "gp"
                              ? advancedNflValue(row, key)
                              : sampleValue(row, key),
                            kind,
                          )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function SplitTables({
  splits,
  group,
}: {
  splits: SplitGroup[];
  group: string;
}) {
  if (splits.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <h2 className="text-center font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
          Splits
        </h2>
        <p className="py-[13px] text-[18px] text-c3">No games this season</p>
      </section>
    );
  }
  const rows = splits.flatMap((item) => item.rows);
  const statColumns = tableStatCells(group, rows);
  return (
    <div className="flex flex-col gap-[13px]">
      {splits.map((item) => (
        <section
          key={item.title}
          className="overflow-clip rounded-[16px] border border-line bg-c2"
        >
          <h2 className="px-[13px] py-[9px] text-center font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
            {item.title}
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-center text-[18px] text-c3">
              <thead>
                <tr className="border-b border-line">
                  <th
                    scope="col"
                    className="px-[9px] py-[9px] text-left text-[14px] font-medium opacity-80"
                  >
                    <span className="sr-only">Split</span>
                  </th>
                  <th
                    scope="col"
                    className="px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                  >
                    GP
                  </th>
                  {statColumns.map((cell) => (
                    <th
                      key={`${cell.key}-${cell.label}`}
                      scope="col"
                      className="px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                    >
                      {cell.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {item.rows.map((row) => (
                  <tr
                    key={row.label}
                    className="border-b border-line last:border-b-0"
                  >
                    <th
                      scope="row"
                      className="whitespace-nowrap px-[9px] py-[9px] text-left text-[18px] font-medium"
                    >
                      {row.label}
                    </th>
                    <td className="px-[9px] py-[9px] tabular-nums">{dash(row.gp)}</td>
                    {statColumns.map((cell) => (
                      <td
                        key={`${cell.key}-${cell.label}`}
                        className="px-[9px] py-[9px] tabular-nums"
                      >
                        {formatNflStat(sampleValue(row, cell.key), cell.kind)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}

function PropOdds({ line }: { line: PlayerPropLine }) {
  if (line.overAmerican == null && line.underAmerican == null) return "—";
  return (
    <span className="inline-flex flex-col items-end leading-tight">
      {line.overAmerican != null ? (
        <span>O {formatAmericanOdds(line.overAmerican)}</span>
      ) : null}
      {line.underAmerican != null ? (
        <span>U {formatAmericanOdds(line.underAmerican)}</span>
      ) : null}
    </span>
  );
}

function BookmakerMenu({
  book,
  onChange,
}: {
  book: string;
  onChange: (next: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-label="Bookmaker"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen((value) => !value)}
        className="inline-flex items-center gap-1.5 rounded-[16px] bg-c1 px-2.5 py-1.5 text-[18px] font-medium text-c3 transition-colors hover:text-c4 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4"
      >
        <OddsBookmakerLabel
          sportsbook={book}
          label={bookDisplayName(book)}
          className="flex items-center gap-1.5 text-[18px] font-medium text-c3"
        />
        <IconChevron className="size-3.5" />
      </button>
      {open ? (
        <ul
          id={listId}
          role="listbox"
          aria-label="Bookmaker"
          className="absolute top-full right-0 z-20 mt-1.5 max-h-56 min-w-[12rem] overflow-y-auto rounded-[16px] border border-line bg-c1 py-0.5"
        >
          {NBA_BOOK_CHIP_ORDER.map((value) => {
            const selected = value === book;
            return (
              <li key={value}>
                <button
                  type="button"
                  role="option"
                  aria-selected={selected}
                  className={`flex w-full items-center px-2.5 py-1.5 text-left text-[18px] text-c3 hover:bg-c2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-c4 ${
                    selected ? "bg-c2" : ""
                  }`}
                  onClick={() => {
                    onChange(value);
                    setOpen(false);
                  }}
                >
                  <OddsBookmakerLabel
                    sportsbook={value}
                    label={bookDisplayName(value)}
                    className="flex items-center gap-1.5 text-[18px] font-medium text-c3"
                  />
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}

function PlayerPropsCard({ profile }: { profile: Profile }) {
  const [book, setBook] = useState("prizepicks");
  const [hasLines, setHasLines] = useState(false);
  const board = useNflPropBoard(book);
  const now = usePregameNow();
  const lines = groupPlayerPropLines(
    excludeStartedPropRows(board.data?.rows ?? [], now),
    { name: profile.name, slug: profile.slug },
  );

  useEffect(() => {
    setHasLines(false);
    setBook("prizepicks");
  }, [profile.slug]);

  useEffect(() => {
    if (lines.length > 0) setHasLines(true);
  }, [lines.length]);

  if (!hasLines && lines.length === 0) return null;

  return (
    <section className="relative z-10 rounded-[16px] border border-line bg-c2">
      <div className="flex items-center justify-between gap-[13px] px-[13px] pt-[9px]">
        <h2 className="font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
          Props
        </h2>
        <BookmakerMenu book={book} onChange={setBook} />
      </div>
      {lines.length === 0 ? (
        <p className="px-[13px] py-[13px] text-[18px] text-c3">No lines</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="text-[14px] text-c3 opacity-80">
                <th className="px-[13px] py-[9px] font-medium">Prop</th>
                <th className="px-[13px] py-[9px] text-right font-medium">Line</th>
                <th className="px-[13px] py-[9px] text-right font-medium">Odds</th>
                <th className="px-[13px] py-[9px] text-right font-medium">Avg</th>
              </tr>
            </thead>
            <tbody>
              {lines.map((line) => (
                <tr key={line.stat} className="border-t border-line text-[18px] text-c3">
                  <td className="px-[13px] py-[9px]">{line.label}</td>
                  <td className="px-[13px] py-[9px] text-right tabular-nums">
                    {oneDecimal(line.line)}
                  </td>
                  <td className="px-[13px] py-[9px] text-right tabular-nums">
                    <PropOdds line={line} />
                  </td>
                  <td className="px-[13px] py-[9px] text-right tabular-nums">
                    {oneDecimal(line.avg)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function mergeStatCells(primary: NflStatCell[], extra: NflStatCell[]): NflStatCell[] {
  const seen = new Set(primary.map((cell) => `${cell.key}:${cell.label}`));
  return [
    ...primary,
    ...extra.filter((cell) => {
      const id = `${cell.key}:${cell.label}`;
      if (seen.has(id)) return false;
      seen.add(id);
      return true;
    }),
  ];
}

function RecentsAverages({
  season,
  l10,
  cells,
  empty,
}: {
  season: Record<string, unknown> | null;
  l10: Record<string, unknown> | null;
  cells: NflStatCell[];
  empty: string;
}) {
  if ((!season && !l10) || cells.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <p className="py-[13px] text-[18px] text-c3">{empty}</p>
      </section>
    );
  }
  return (
    <section className="overflow-clip rounded-[16px] border border-line bg-c2">
      <div
        className="overflow-x-auto focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-c4"
        role="region"
        aria-label="Season and L10 averages"
        tabIndex={0}
      >
        <table
          aria-label="Season and L10 averages"
          className="w-full min-w-[720px] border-collapse text-center text-[18px] text-c3"
        >
          <thead>
            <tr className="border-b border-line">
              <th
                scope="col"
                className="px-[9px] py-[9px] text-left text-[14px] font-medium opacity-80"
              >
                <span className="sr-only">Split</span>
              </th>
              {cells.map((cell) => (
                <th
                  key={`${cell.key}-${cell.label}`}
                  scope="col"
                  className="whitespace-nowrap px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                >
                  {cell.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(
              [
                ["Regular Season", season],
                ["L10", l10],
              ] as const
            ).map(([label, sample]) => (
              <tr key={label} className="border-b border-line last:border-b-0">
                <th
                  scope="row"
                  className="whitespace-nowrap px-[9px] py-[9px] text-left text-[14px] font-medium"
                >
                  {label}
                </th>
                {cells.map((cell) => (
                  <td
                    key={`${cell.key}-${cell.label}`}
                    className="px-[9px] py-[9px] tabular-nums"
                  >
                    {sample
                      ? formatNflStat(sampleValue(sample, cell.key), cell.kind)
                      : "—"}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function RecentsTab({
  profile,
  seasonCells,
  seasonEmpty,
}: {
  profile: Profile;
  seasonCells: NflStatCell[];
  seasonEmpty: string;
}) {
  const l10Cells = hasCountingStats(profile.position_group)
    ? overviewStatCells(profile.position_group, profile.l10)
    : profile.l10
      ? [{ key: "gp", label: "GP", kind: "count" as const }]
      : [];
  const averageCells = mergeStatCells(seasonCells, l10Cells);
  const logCells = tableStatCells(profile.position_group, profile.games);
  return (
    <div className="flex flex-col gap-[13px]">
      <RecentsAverages
        season={profile.season}
        l10={profile.l10}
        cells={averageCells}
        empty={seasonEmpty}
      />
      <section className="overflow-clip rounded-[16px] border border-line bg-c2">
        <h2 className="px-[13px] py-[9px] font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
          Game Logs
        </h2>
        {profile.games.length === 0 ? (
          <p className="px-[13px] pb-[13px] text-[18px] text-c3">No games this season</p>
        ) : (
          <div
            className="overflow-x-auto focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-c4"
            role="region"
            aria-label="Season game logs"
            tabIndex={0}
          >
            <table className="w-full min-w-[720px] border-collapse text-center text-[18px] text-c3">
              <thead>
                <tr className="border-b border-line">
                  {["Date", "Wk", "Opp", "Result"].map((label) => (
                    <th
                      key={label}
                      scope="col"
                      className="whitespace-nowrap px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                    >
                      {label}
                    </th>
                  ))}
                  {logCells.map((cell) => (
                    <th
                      key={`${cell.key}-${cell.label}`}
                      scope="col"
                      className="whitespace-nowrap px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                    >
                      {cell.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {profile.games.map((game, index) => (
                  <tr
                    key={`${game.date}-${game.opp}-${index}`}
                    className="border-b border-line last:border-b-0"
                  >
                    <td className="whitespace-nowrap px-[9px] py-[9px] tabular-nums">
                      {formatLogDate(game.date)}
                    </td>
                    <td className="px-[9px] py-[9px] tabular-nums">{dash(game.week)}</td>
                    <td className="whitespace-nowrap px-[9px] py-[9px]">
                      {game.opp
                        ? `${game.home_away === "home" ? "vs" : "at"} ${game.opp}`
                        : "—"}
                    </td>
                    <td className="whitespace-nowrap px-[9px] py-[9px] tabular-nums">
                      {scoreText(game)}
                    </td>
                    {logCells.map((cell) => (
                      <td
                        key={`${cell.key}-${cell.label}`}
                        className="px-[9px] py-[9px] tabular-nums"
                      >
                        {formatNflStat(sampleValue(game, cell.key), cell.kind, true)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function ProfileBody({ profile }: { profile: Profile }) {
  const color = profile.team_color
    ? brighterTeamColor(profile.team_color, profile.team_alternate_color)
    : gamesNflTeamColor(profile.team_abbrev ?? "", "#1e1c16");
  const ink = slabInk(color);
  const teamLabel = profile.team_abbrev
    ? nflTeamName(profile.team_abbrev, profile.team_name || profile.team_abbrev)
    : profile.team_name || "";
  const latest = profile.games[0] ?? null;
  const bio = profile.bio;
  const positionLine = headerPositionLine(bio);
  const showBoxes = headerStatPlan(profile) != null;
  const seasonEmpty = seasonEmptyCopy(profile);
  const counting = hasCountingStats(profile.position_group);
  const gpCell = [{ key: "gp", label: "GP", kind: "count" as const }];
  const seasonCells = counting
    ? overviewStatCells(profile.position_group, profile.season)
    : profile.season
      ? gpCell
      : [];
  const careerCells = counting
    ? overviewStatCells(profile.position_group, profile.career)
    : profile.career
      ? gpCell
      : [];
  const latestCells = latest
    ? overviewStatCells(profile.position_group, latest)
    : [];
  const lastFiveCells = lastFiveStatCells(
    profile.position_group,
    profile.games[0] ?? null,
  );
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab");
  const tab: ProfileTab =
    requested === "stats" || requested === "splits" || requested === "recents"
      ? requested
      : "overview";

  function selectTab(next: ProfileTab) {
    const search = new URLSearchParams(params);
    if (next === "overview") search.delete("tab");
    else search.set("tab", next);
    setParams(search, { replace: true });
  }

  return (
    <>
      <header
        className={`relative overflow-clip rounded-[16px] border border-line ${ink}`}
        style={{ backgroundColor: color }}
      >
        <div
          className={`relative z-10 grid grid-cols-1 @min-[648px]/game:grid-cols-[max-content_minmax(0,1fr)] @min-[648px]/game:grid-rows-[157px_auto] @min-[800px]/game:h-[157px] @min-[800px]/game:grid-rows-[157px] ${
            showBoxes
              ? "@min-[800px]/game:grid-cols-[auto_minmax(0,1fr)_337px]"
              : "@min-[800px]/game:grid-cols-[auto_minmax(0,1fr)]"
          }`}
        >
          <div className="relative order-2 mx-auto h-[144px] w-[200px] @min-[648px]/game:order-1 @min-[648px]/game:col-start-1 @min-[648px]/game:row-start-1 @min-[648px]/game:ml-[13px] @min-[648px]/game:self-end">
            <Headshot
              name={profile.name}
              url={profile.headshot_url}
              className="relative z-10 block h-[144px] w-[200px] object-cover object-top"
            />
          </div>
          <div className="relative z-10 order-1 flex min-w-0 flex-col items-center px-[13px] pt-[18px] @min-[648px]/game:order-2 @min-[648px]/game:col-start-2 @min-[648px]/game:row-start-1 @min-[648px]/game:items-start @min-[648px]/game:justify-center @min-[648px]/game:self-stretch @min-[648px]/game:py-0 @min-[648px]/game:pl-[13px] @min-[648px]/game:pr-[13px]">
            <h1 className="w-full text-center font-[family-name:var(--font-ui)] text-[36px] font-semibold leading-[1.1] tracking-normal text-balance @min-[648px]/game:text-left">
              {profile.name}
            </h1>
            {teamLabel || positionLine ? (
              <div className="mt-[8px] flex items-center gap-[9px] text-[18px]">
                {teamLabel ? (
                  <span className="inline-flex h-[30px] items-center rounded-full bg-c3 px-[11px] text-[18px] text-c1">
                    {teamLabel}
                  </span>
                ) : null}
                {positionLine ? <span>{positionLine}</span> : null}
              </div>
            ) : null}
          </div>
          <HeaderStatBoxes profile={profile} ink={ink} />
        </div>
      </header>

      <ProfileTabs tab={tab} onSelect={selectTab} />

      {tab === "stats" ? (
        <SeasonStats seasons={profile.seasons ?? []} group={profile.position_group} />
      ) : tab === "splits" ? (
        <SplitTables splits={profile.splits ?? []} group={profile.position_group} />
      ) : tab === "recents" ? (
        <RecentsTab
          profile={profile}
          seasonCells={seasonCells}
          seasonEmpty={seasonEmpty}
        />
      ) : (
      <div className="grid grid-cols-1 gap-[13px] @min-[648px]/game:grid-cols-2">
        <div className="flex min-w-0 flex-col gap-[13px]">
          {bio ? (
            <section
              className={`rounded-[16px] border border-line p-[13px] ${ink}`}
              style={{ backgroundColor: color }}
            >
              <div className="grid grid-cols-3 gap-[13px]">
                <StatCell value={dash(bio.position)} label="Position" ink={ink} />
                <StatCell
                  value={bio.jersey ? `#${bio.jersey}` : "—"}
                  label="Number"
                  ink={ink}
                />
                <StatCell
                  value={bio.age != null ? `${bio.age} years` : "—"}
                  label={formatBioDate(bio.birth_date)}
                  ink={ink}
                />
                <StatCell value={dash(bio.height)} label="Height" ink={ink} />
                <StatCell value={dash(bio.weight)} label="Weight" ink={ink} />
                <StatCell
                  value={
                    bio.experience_years == null
                      ? "—"
                      : bio.experience_years === 0
                        ? "Rookie"
                        : bio.experience_years === 1
                          ? "1 year"
                          : `${bio.experience_years} years`
                  }
                  label="Experience"
                  ink={ink}
                />
              </div>
            </section>
          ) : null}
          <AveragesCard
            title={`${profile.season?.label ?? "2026"} Regular Season`}
            sample={profile.season}
            cells={seasonCells}
            empty={seasonEmpty}
            teamColor={color}
          />
          <AveragesCard
            title="Career Regular Season"
            sample={profile.career}
            cells={careerCells}
            empty="Career stats unavailable"
          />
          <PlayerPropsCard profile={profile} />
        </div>
        <div className="flex min-w-0 flex-col gap-[13px]">
          {latest ? (
            <section className="overflow-clip rounded-[16px] border border-line bg-c2">
              <h2 className="px-[13px] pt-[9px] font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
                Latest Performance
              </h2>
              <div className="flex min-h-[76px] items-end gap-[13px] border-b border-line px-[13px]">
                <Headshot
                  name={profile.name}
                  url={profile.headshot_url}
                  className="h-[75px] w-[100px] shrink-0 object-cover object-top"
                />
                <div className="min-w-0 pb-[13px]">
                  <div className="truncate text-[18px] text-c3">{profile.name}</div>
                  <div className="flex flex-wrap items-center gap-1 text-[14px] text-c3 opacity-80">
                    <span>{formatGameDate(latest.date)}</span>
                    <span>·</span>
                    <span>{latest.home_away === "home" ? "vs" : "at"}</span>
                    {latest.opp && nflTeamLogoUrl(latest.opp) ? (
                      <img
                        src={nflTeamLogoUrl(latest.opp)!}
                        alt=""
                        className="size-4 object-contain"
                      />
                    ) : null}
                    <span>{latest.opp ?? "—"}</span>
                    <span>·</span>
                    <span className="tabular-nums">{scoreText(latest)}</span>
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap gap-[13px] px-[13px] py-[13px]">
                {(latestCells.length > 0 ? latestCells : lastFiveCells).map((cell) => (
                  <div key={`${cell.key}-${cell.label}`} className="min-w-[3.5rem] text-center">
                    <div className="text-[18px] tabular-nums text-c3">
                      {formatNflStat(sampleValue(latest, cell.key), cell.kind, true)}
                    </div>
                    <div className="text-[14px] text-c3 opacity-80">{cell.label}</div>
                  </div>
                ))}
              </div>
            </section>
          ) : null}
          <section className="overflow-clip rounded-[16px] border border-line bg-c2">
            <h2 className="px-[13px] py-[9px] font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
              Last 5 Games
            </h2>
            {profile.games.length === 0 ? (
              <p className="px-[13px] pb-[13px] text-[18px] text-c3">
                No games this season
              </p>
            ) : (
              <ul>
                {profile.games.slice(0, LAST_FIVE).map((game, index, shown) => (
                  <li
                    key={`${game.date}-${game.opp}-${index}`}
                    className={`flex min-h-[74px] items-center gap-2 px-[13px] ${
                      index < shown.length - 1 ? "border-b border-line" : ""
                    }`}
                  >
                    <div className="shrink-0">
                      <div className="whitespace-nowrap text-[14px] text-c3 opacity-80">
                        {formatLogDate(game.date)}
                      </div>
                      <div className="flex items-center gap-1 text-[18px] text-c3">
                        <span>{game.home_away === "home" ? "vs" : "at"}</span>
                        {game.opp && nflTeamLogoUrl(game.opp) ? (
                          <img
                            src={nflTeamLogoUrl(game.opp)!}
                            alt=""
                            className="size-4 object-contain"
                          />
                        ) : null}
                        <span>{game.opp ?? "—"}</span>
                      </div>
                    </div>
                    <div className="shrink-0 text-right text-[18px] tabular-nums text-c3">
                      {scoreText(game)}
                    </div>
                    <div className="grid min-w-0 flex-1 grid-cols-4 gap-1 text-center">
                      {lastFiveStatCells(profile.position_group, game).map((cell) => (
                        <div key={`${cell.key}-${cell.label}`}>
                          <div className="text-[14px] text-c3 opacity-80">{cell.label}</div>
                          <div className="text-[18px] tabular-nums text-c3">
                            {formatNflStat(
                              sampleValue(game, cell.key),
                              cell.kind,
                              true,
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
      )}
    </>
  );
}

export function NflPlayerProfilePage() {
  const { playerSlug } = useParams<{ playerSlug: string }>();
  const query = useNflPlayerProfile(playerSlug);
  const status = (query.error as (Error & { status?: number }) | null)?.status;

  useEffect(() => {
    if (query.data?.name) document.title = query.data.name;
  }, [query.data?.name]);

  if (query.isLoading) {
    return (
      <GamesPageFrame>
        <div className={PAGE_SHELL}>
          <div className={COLUMN}>
            <BackLink />
            <div className="h-[157px] animate-pulse rounded-[16px] border border-line bg-c2 @max-[647px]/game:h-[220px]" />
            <div className="grid grid-cols-1 gap-[13px] @min-[648px]/game:grid-cols-2">
              <div className="flex flex-col gap-[13px]">
                <div className="h-40 animate-pulse rounded-[16px] bg-c2" />
                <div className="h-48 animate-pulse rounded-[16px] bg-c2" />
                <div className="h-48 animate-pulse rounded-[16px] bg-c2" />
              </div>
              <div className="flex flex-col gap-[13px]">
                <div className="h-56 animate-pulse rounded-[16px] bg-c2" />
                <div className="h-80 animate-pulse rounded-[16px] bg-c2" />
              </div>
            </div>
          </div>
        </div>
      </GamesPageFrame>
    );
  }

  if (query.isError || !query.data) {
    return (
      <GamesPageFrame>
        <div className={`${PAGE_SHELL} text-center`}>
          <div className={COLUMN}>
            <BackLink />
            <p className="text-[18px] text-c3">
              {status === 404 ? "Player not found" : "Unable to load player"}
            </p>
          </div>
        </div>
      </GamesPageFrame>
    );
  }

  return (
    <GamesPageFrame>
      <div className={PAGE_SHELL}>
        <div className={COLUMN}>
          <BackLink />
          <ProfileBody profile={query.data} />
        </div>
      </div>
    </GamesPageFrame>
  );
}
