import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { MLB_GAME_WRAP, mlbSlabInk } from "@/features/mlb/game/mlbGameLayout";
import { gamesMlbTeamColor } from "@/features/mlb/league/mlbTeamColors";
import { mlbTeamLogoUrl } from "@/features/mlb/league/mlbTeamLogos";
import { MlbHeaderTeamLogo } from "@/features/mlb/player/MlbHeaderTeamLogo";
import { formatAmericanOdds } from "@/features/mlb/lib/mlbOddsBoard";
import { bookDisplayName } from "@/features/mlb/lib/mlbBookLabels";
import { useMlbPlayerProfile } from "@/features/mlb/hooks/useMlbPlayerProfile";
import { useMlbPropBoard } from "@/features/mlb/hooks/useMlbPropBoard";
import { BOOK_CHIP_ORDER } from "@/features/mlb/league/sortMlbPropBoard";
import {
  dash,
  formatBioDate,
  formatGameDate,
  formatLogDate,
  oneDecimal,
} from "@/features/nba/player/nbaPlayerDates";
import {
  groupPlayerPropLines,
  type PlayerPropLine,
} from "@/features/mlb/player/mlbPlayerProps";
import type { ApiMlbPlayerProfile } from "@/shared/lib/api";
import { excludeStartedPropRows, usePregameNow } from "@/shared/lib/pregameProps";
import { IconChevron } from "@/shared/ui/Icons";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import { PlayerStatsHeader, type PlayerStatsView } from "@/shared/ui/PlayerStatsHeader";

const PAGE_SHELL = `w-full overflow-x-clip py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const COLUMN = `${MLB_GAME_WRAP} mx-auto w-full max-w-[860px]`;
const STAT_GRID =
  "grid grid-cols-5 gap-[13px] px-0 py-[13px] text-center";

type Profile = ApiMlbPlayerProfile;
type Game = Profile["games"][number];
type Averages = NonNullable<Profile["career"]>;
type SeasonLine = Profile["seasons"][number];
type SplitGroup = Profile["splits"][number];
type ProfileTab = "overview" | "recents" | "stats" | "splits";
type Role = Profile["role"];
const LAST_FIVE = 5;

type HeaderStat = {
  key: keyof Averages;
  label: string;
  spoken: string;
  kind: "avg" | "era" | "count";
  lowerBetter?: boolean;
};

const HITTING_HEADER: HeaderStat[] = [
  { key: "avg", label: "AVG", spoken: "batting average", kind: "avg" },
  { key: "hr", label: "HR", spoken: "home runs", kind: "count" },
  { key: "rbi", label: "RBI", spoken: "runs batted in", kind: "count" },
];
const PITCHING_HEADER: HeaderStat[] = [
  { key: "era", label: "ERA", spoken: "earned run average", kind: "era", lowerBetter: true },
  { key: "whip", label: "WHIP", spoken: "walks and hits per inning", kind: "era", lowerBetter: true },
  { key: "so", label: "SO", spoken: "strikeouts", kind: "count" },
];

const HITTING_OVERVIEW = [
  ["avg", "AVG"],
  ["hr", "HR"],
  ["rbi", "RBI"],
  ["sb", "SB"],
  ["obp", "OBP"],
  ["slg", "SLG"],
  ["ops", "OPS"],
  ["r", "R"],
  ["h", "H"],
  ["so", "SO"],
] as const;
const PITCHING_OVERVIEW = [
  ["era", "ERA"],
  ["whip", "WHIP"],
  ["so", "SO"],
  ["ip", "IP"],
  ["w", "W"],
  ["l", "L"],
  ["sv", "SV"],
  ["k9", "K/9"],
  ["bb9", "BB/9"],
  ["gs", "GS"],
] as const;

function headerStats(role: Role): HeaderStat[] {
  return role === "pitching" ? PITCHING_HEADER : HITTING_HEADER;
}

function overviewCells(role: Role) {
  return role === "pitching" ? PITCHING_OVERVIEW : HITTING_OVERVIEW;
}

function displayRole(profile: Profile): Role {
  return profile.role === "pitching" ? "pitching" : "hitting";
}

function battingAvg(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return value.toFixed(3).replace(/^0/, "");
}

function rateTwo(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  return value.toFixed(2);
}

function formatStat(key: string, value: unknown): string {
  if (value == null || value === "") return "—";
  if (key === "avg" || key === "obp" || key === "slg" || key === "ops" || key === "iso" || key === "babip") {
    return battingAvg(Number(value));
  }
  if (key === "era" || key === "whip" || key === "k9" || key === "bb9" || key === "hr9" || key === "fip") {
    return rateTwo(Number(value));
  }
  if (key === "ip") return String(value);
  if (typeof value === "number") {
    return Number.isInteger(value) ? String(value) : oneDecimal(value);
  }
  return dash(value as string | number | null);
}

function headerShown(stat: HeaderStat, value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) return "—";
  if (stat.kind === "avg") return battingAvg(value);
  if (stat.kind === "era") return rateTwo(value);
  return String(Math.round(value));
}

function headerStatPlan(profile: Profile): {
  averages: Averages | NonNullable<Profile["season"]>;
  caption: string;
  compareCareer: boolean;
} | null {
  const rookie = profile.bio?.experience_years === 0;
  if (profile.season) {
    const compareCareer = Boolean(profile.career) && !rookie;
    return {
      averages: profile.season,
      caption: compareCareer ? "This season vs career" : "This season",
      compareCareer,
    };
  }
  if (profile.career) {
    return { averages: profile.career, caption: "Career", compareCareer: false };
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
    <div
      className="relative z-10 order-3 col-span-full w-full border-t border-line p-[13px] @min-[800px]/game:col-span-1 @min-[800px]/game:col-start-3 @min-[800px]/game:row-start-1 @min-[800px]/game:mr-[13px] @min-[800px]/game:w-[262px] @min-[800px]/game:shrink-0 @min-[800px]/game:self-center @min-[800px]/game:border-t-0 @min-[800px]/game:p-0"
    >
      <div className="flex gap-[9px]">
        {headerStats(profile.role).map((stat) => (
          <HeaderStatBox
            key={stat.key}
            stat={stat}
            value={plan.averages[stat.key] as number | null | undefined}
            career={
              plan.compareCareer
                ? (profile.career?.[stat.key] as number | null | undefined)
                : undefined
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
  stat: HeaderStat;
  value: number | null | undefined;
  career: number | null | undefined;
  compareCareer: boolean;
}) {
  const shown = headerShown(stat, value);
  const canCompare =
    compareCareer &&
    value != null &&
    career != null &&
    !Number.isNaN(value) &&
    !Number.isNaN(career);
  // Counting stats like HR and RBI are season totals, so a career delta would
  // always look like a collapse. Show the career total instead of an arrow.
  const compareRate = canCompare && stat.kind !== "count";
  const careerTotal = canCompare && stat.kind === "count" ? headerShown(stat, career) : null;
  const rawDelta = compareRate ? value - career : null;
  const better =
    rawDelta == null
      ? null
      : stat.lowerBetter
        ? rawDelta < 0
        : rawDelta > 0;
  const worse =
    rawDelta == null
      ? null
      : stat.lowerBetter
        ? rawDelta > 0
        : rawDelta < 0;
  const deltaLabel =
    rawDelta == null
      ? null
      : stat.kind === "avg"
        ? battingAvg(Math.abs(rawDelta))
        : rateTwo(Math.abs(rawDelta));
  const ariaLabel =
    value == null || Number.isNaN(value)
      ? `${stat.spoken} unavailable`
      : careerTotal != null
        ? `${shown} ${stat.spoken}, career ${careerTotal}`
        : rawDelta == null
          ? `${shown} ${stat.spoken}`
          : rawDelta > 0
            ? `${shown} ${stat.spoken}, up ${deltaLabel} from career`
            : rawDelta < 0
              ? `${shown} ${stat.spoken}, down ${deltaLabel} from career`
              : `${shown} ${stat.spoken}, unchanged from career`;
  return (
    <div
      aria-label={ariaLabel}
      className="min-w-0 flex-1 rounded-[12px] bg-c2 px-[6px] py-[9px] text-center text-c3"
    >
      <div aria-hidden="true">
        <div className="text-[14px] opacity-80">{stat.label}</div>
        <div className="text-[26px] font-semibold tabular-nums">{shown}</div>
        {careerTotal != null ? (
          <div className="text-[14px] tabular-nums text-c3">{careerTotal}</div>
        ) : rawDelta != null ? (
          <div
            className={`text-[14px] tabular-nums ${
              better ? "text-emerald-300" : worse ? "text-rose-300" : "text-c3"
            }`}
          >
            {rawDelta > 0 ? (
              <>
                <span aria-hidden="true">▲</span>
                {` ${deltaLabel}`}
              </>
            ) : rawDelta < 0 ? (
              <>
                <span aria-hidden="true">▼</span>
                {` ${deltaLabel}`}
              </>
            ) : stat.kind === "avg" ? (
              ".000"
            ) : (
              "0.00"
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}

function BackLink() {
  const navigate = useNavigate();
  return (
    <Link
      to="/mlb/matchups"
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

function AveragesCard({
  title,
  averages,
  empty,
  teamColor,
  role,
}: {
  title: string;
  averages: Averages | null;
  empty: string;
  teamColor?: string;
  role: Role;
}) {
  const ink = teamColor ? mlbSlabInk(teamColor) : "text-c3";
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
      {averages ? (
        <div className={STAT_GRID}>
          {overviewCells(role).map(([key, label]) => (
            <StatCell
              key={key}
              value={formatStat(key, averages[key as keyof Averages])}
              label={label}
              ink={ink}
            />
          ))}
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

function hittingAdvancedColumns() {
  return [
    ["gp", "GP"],
    ["ops", "OPS"],
    ["iso", "ISO"],
    ["babip", "BABIP"],
    ["bb_pct", "BB%"],
    ["k_pct", "K%"],
  ] as const;
}

function pitchingAdvancedColumns() {
  return [
    ["gp", "GP"],
    ["fip", "FIP"],
    ["k9", "K/9"],
    ["bb9", "BB/9"],
    ["hr9", "HR/9"],
    ["whip", "WHIP"],
  ] as const;
}

function SeasonStats({
  seasons,
  role,
}: {
  seasons: SeasonLine[];
  role: Role;
}) {
  const [view, setView] = useState<PlayerStatsView>("basic");
  if (seasons.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <PlayerStatsHeader view={view} onChange={setView} padded={false} />
        <p className="py-[13px] text-[18px] text-c3">Season stats unavailable</p>
      </section>
    );
  }
  const columns =
    role === "pitching"
      ? ([
          ["label", "Season"],
          ["team_abbrev", "Team"],
          ["gp", "GP"],
          ["era", "ERA"],
          ["whip", "WHIP"],
          ["so", "SO"],
          ["ip", "IP"],
          ["w", "W"],
          ["l", "L"],
          ["sv", "SV"],
        ] as const)
      : ([
          ["label", "Season"],
          ["team_abbrev", "Team"],
          ["gp", "GP"],
          ["avg", "AVG"],
          ["hr", "HR"],
          ["rbi", "RBI"],
          ["sb", "SB"],
          ["obp", "OBP"],
          ["slg", "SLG"],
          ["ops", "OPS"],
        ] as const);
  const advancedCols =
    role === "pitching" ? pitchingAdvancedColumns() : hittingAdvancedColumns();
  return (
    <section className="overflow-clip rounded-[16px] border border-line bg-c2">
      <PlayerStatsHeader view={view} onChange={setView} />
      {view === "advanced" ? (
        <div
          className="overflow-x-auto focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-c4"
          role="region"
          aria-label="Advanced season stats"
          tabIndex={0}
        >
          <table className="w-full min-w-[720px] border-collapse text-center text-[18px] text-c3">
            <thead>
              <tr className="border-b border-line">
                <th
                  scope="col"
                  className="sticky left-0 z-10 bg-c2 px-[9px] py-[9px] text-[14px] font-medium"
                >
                  <span className="opacity-80">Season</span>
                </th>
                {advancedCols.map(([key, label]) => (
                  <th
                    key={key}
                    scope="col"
                    className="whitespace-nowrap px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {seasons.map((row) => (
                <tr
                  key={`${row.label}-${row.team_abbrev ?? ""}`}
                  className="border-b border-line last:border-b-0"
                >
                  <td className="sticky left-0 z-10 bg-c2 px-[9px] py-[9px] tabular-nums whitespace-nowrap">
                    {dash(row.label)}
                  </td>
                  {advancedCols.map(([key]) => (
                    <td key={key} className="px-[9px] py-[9px] tabular-nums">
                      {key === "gp"
                        ? dash(row.gp)
                        : formatStat(
                            key,
                            row.advanced?.[key as keyof NonNullable<SeasonLine["advanced"]>],
                          )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] border-collapse text-center text-[18px] text-c3">
            <thead>
              <tr className="border-b border-line">
                {columns.map(([key, label]) => (
                  <th
                    key={key}
                    scope="col"
                    className="px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {seasons.map((row) => (
                <tr
                  key={`${row.label}-${row.team_abbrev ?? ""}`}
                  className="border-b border-line last:border-b-0"
                >
                  {columns.map(([key]) => (
                    <td
                      key={key}
                      className={`px-[9px] py-[9px] tabular-nums ${
                        key === "label" || key === "team_abbrev" ? "whitespace-nowrap" : ""
                      }`}
                    >
                      {key === "label" || key === "team_abbrev"
                        ? dash(row[key])
                        : formatStat(key, row[key as keyof SeasonLine])}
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
  role,
}: {
  splits: SplitGroup[];
  role: Role;
}) {
  if (splits.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <h2 className="font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
          Splits
        </h2>
        <p className="py-[13px] text-[18px] text-c3">No games this season</p>
      </section>
    );
  }
  const columns =
    role === "pitching"
      ? ([
          ["gp", "GP"],
          ["era", "ERA"],
          ["whip", "WHIP"],
          ["so", "SO"],
          ["ip", "IP"],
          ["w", "W"],
          ["l", "L"],
        ] as const)
      : ([
          ["gp", "GP"],
          ["avg", "AVG"],
          ["hr", "HR"],
          ["rbi", "RBI"],
          ["obp", "OBP"],
          ["slg", "SLG"],
          ["ops", "OPS"],
        ] as const);
  return (
    <div className="flex flex-col gap-[13px]">
      {splits.map((group) => (
        <section
          key={group.title}
          className="overflow-clip rounded-[16px] border border-line bg-c2"
        >
          <h2 className="px-[13px] py-[9px] font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
            {group.title}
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
                  {columns.map(([key, label]) => (
                    <th
                      key={key}
                      scope="col"
                      className="px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                    >
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {group.rows.map((row) => (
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
                    {columns.map(([key]) => (
                      <td key={key} className="px-[9px] py-[9px] tabular-nums">
                        {formatStat(key, row[key as keyof typeof row])}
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

function logColumns(role: Role) {
  return role === "pitching"
    ? ([
        ["date", "Date"],
        ["opp", "Opp"],
        ["result", "Result"],
        ["ip", "IP"],
        ["h", "H"],
        ["er", "ER"],
        ["bb", "BB"],
        ["so", "SO"],
        ["era", "ERA"],
      ] as const)
    : ([
        ["date", "Date"],
        ["opp", "Opp"],
        ["result", "Result"],
        ["ab", "AB"],
        ["r", "R"],
        ["h", "H"],
        ["hr", "HR"],
        ["rbi", "RBI"],
        ["bb", "BB"],
        ["so", "SO"],
        ["sb", "SB"],
      ] as const);
}

function logCell(game: Game, key: string): string {
  if (key === "date") return formatLogDate(game.date);
  if (key === "opp") {
    const side = game.home_away === "home" ? "vs" : "at";
    return game.opp ? `${side} ${game.opp}` : "—";
  }
  if (key === "result") return scoreText(game);
  return formatStat(key, game[key as keyof Game]);
}

function RecentsAverages({
  season,
  l10,
  role,
}: {
  season: Averages | null;
  l10: Averages | null;
  role: Role;
}) {
  if (!season && !l10) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <p className="py-[13px] text-[18px] text-c3">No games this season</p>
      </section>
    );
  }
  const columns = overviewCells(role);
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
              {columns.map(([key, label]) => (
                <th
                  key={key}
                  scope="col"
                  className="whitespace-nowrap px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                >
                  {label}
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
            ).map(([label, averages]) => (
              <tr key={label} className="border-b border-line last:border-b-0">
                <th
                  scope="row"
                  className="whitespace-nowrap px-[9px] py-[9px] text-left text-[14px] font-medium"
                >
                  {label}
                </th>
                {columns.map(([key]) => (
                  <td key={key} className="px-[9px] py-[9px] tabular-nums">
                    {averages ? formatStat(key, averages[key as keyof Averages]) : "—"}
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
}: {
  profile: Profile;
}) {
  const role = displayRole(profile);
  const pitching = profile.role === "two-way" ? profile.pitching : null;
  return (
    <div className="flex flex-col gap-[13px]">
      <RecentsAverages season={profile.season} l10={profile.l10} role={role} />
      {pitching ? (
        <RecentsAverages
          season={pitching.season}
          l10={pitching.l10}
          role="pitching"
        />
      ) : null}
      <GameLogs games={profile.games} role={role} />
      {pitching?.games.length ? (
        <GameLogs games={pitching.games} role="pitching" title="Pitching Game Logs" />
      ) : null}
    </div>
  );
}

function GameLogs({
  games,
  role,
  title = "Game Logs",
}: {
  games: Game[];
  role: Role;
  title?: string;
}) {
  const columns = logColumns(role);
  return (
    <section className="overflow-clip rounded-[16px] border border-line bg-c2">
      <h2 className="px-[13px] py-[9px] font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
        {title}
      </h2>
      {games.length === 0 ? (
        <p className="px-[13px] pb-[13px] text-[18px] text-c3">No games this season</p>
      ) : (
        <div
          className="overflow-x-auto focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-c4"
          role="region"
          aria-label="Season game logs"
          tabIndex={0}
        >
          <table className="w-full min-w-[860px] border-collapse text-center text-[18px] text-c3">
            <thead>
              <tr className="border-b border-line">
                {columns.map(([key, label]) => (
                  <th
                    key={key}
                    scope="col"
                    className="whitespace-nowrap px-[9px] py-[9px] text-[14px] font-medium opacity-80"
                  >
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {games.map((game, index) => (
                <tr
                  key={`${game.date}-${game.opp}-${index}`}
                  className="border-b border-line last:border-b-0"
                >
                  {columns.map(([key]) => (
                    <td
                      key={key}
                      className={`px-[9px] py-[9px] tabular-nums ${
                        key === "date" || key === "opp" || key === "result"
                          ? "whitespace-nowrap"
                          : ""
                      }`}
                    >
                      {logCell(game, key)}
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
          {BOOK_CHIP_ORDER.map((value) => {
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
  const board = useMlbPropBoard(book);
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

function lastFiveCells(game: Game, role: Role) {
  if (role === "pitching") {
    return [
      ["IP", game.ip],
      ["SO", game.so],
      ["ER", game.er],
      ["H", game.h],
    ] as const;
  }
  return [
    ["AB", game.ab],
    ["H", game.h],
    ["HR", game.hr],
    ["RBI", game.rbi],
  ] as const;
}

function ProfileBody({ profile }: { profile: Profile }) {
  const color = gamesMlbTeamColor(
    profile.team_abbrev ?? "",
    profile.team_color ?? "#1e1c16",
  );
  const ink = mlbSlabInk(color);
  const teamLabel = profile.team_name || profile.team_abbrev || "";
  const latest = profile.games[0] ?? null;
  const bio = profile.bio;
  const positionLine = headerPositionLine(bio);
  const showBoxes = headerStatPlan(profile) != null;
  const role = displayRole(profile);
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
              ? "@min-[800px]/game:grid-cols-[auto_minmax(0,1fr)_275px]"
              : "@min-[800px]/game:grid-cols-[auto_minmax(0,1fr)]"
          }`}
        >
          <div className="relative order-2 mx-auto h-[144px] w-[200px] @min-[648px]/game:order-1 @min-[648px]/game:col-start-1 @min-[648px]/game:row-start-1 @min-[648px]/game:ml-[13px] @min-[648px]/game:self-end">
            <MlbHeaderTeamLogo teamAbbrev={profile.team_abbrev} />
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
        <div className="flex flex-col gap-[13px]">
          <SeasonStats seasons={profile.seasons ?? []} role={role} />
          {profile.role === "two-way" && profile.pitching ? (
            <SeasonStats
              seasons={profile.pitching.seasons ?? []}
              role="pitching"
            />
          ) : null}
        </div>
      ) : tab === "splits" ? (
        <div className="flex flex-col gap-[13px]">
          <SplitTables splits={profile.splits ?? []} role={role} />
          {profile.role === "two-way" && profile.pitching ? (
            <SplitTables splits={profile.pitching.splits ?? []} role="pitching" />
          ) : null}
        </div>
      ) : tab === "recents" ? (
        <RecentsTab profile={profile} />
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
            averages={profile.season}
            empty="No games this season"
            teamColor={color}
            role={role}
          />
          {profile.role === "two-way" && profile.pitching ? (
            <AveragesCard
              title={`${profile.pitching.season?.label ?? "2026"} Pitching`}
              averages={profile.pitching.season}
              empty="No pitching games this season"
              teamColor={color}
              role="pitching"
            />
          ) : null}
          <AveragesCard
            title="Career Regular Season"
            averages={profile.career}
            empty="Career stats unavailable"
            role={role}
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
                    {latest.opp && mlbTeamLogoUrl(latest.opp) ? (
                      <img
                        src={mlbTeamLogoUrl(latest.opp)!}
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
                {lastFiveCells(latest, role).map(([label, value]) => (
                  <div key={label} className="min-w-[3.5rem] text-center">
                    <div className="text-[18px] tabular-nums text-c3">{dash(value)}</div>
                    <div className="text-[14px] text-c3 opacity-80">{label}</div>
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
                        {game.opp && mlbTeamLogoUrl(game.opp) ? (
                          <img
                            src={mlbTeamLogoUrl(game.opp)!}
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
                      {lastFiveCells(game, role).map(([label, value]) => (
                        <div key={label}>
                          <div className="text-[14px] text-c3 opacity-80">{label}</div>
                          <div className="text-[18px] tabular-nums text-c3">
                            {dash(value)}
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

export function MlbPlayerProfilePage() {
  const { playerSlug } = useParams<{ playerSlug: string }>();
  const query = useMlbPlayerProfile(playerSlug);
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
