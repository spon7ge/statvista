import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { NBA_GAME_WRAP } from "@/features/basketball/game/nbaGameLayout";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { resolveNbaTeamColor } from "@/features/basketball/league/nbaTeamColors";
import { brighterTeamColor } from "@/shared/lib/brighterTeamColor";
import { nbaTeamLogoUrl } from "@/features/nba/league/nbaTeamLogos";
import { NbaHeaderTeamLogo } from "@/features/nba/player/NbaHeaderTeamLogo";
import { nbaTeamName } from "@/features/basketball/league/nbaTeamNames";
import { formatAmericanOdds } from "@/features/basketball/lib/wnbaOddsBoard";
import { bookDisplayName } from "@/features/basketball/lib/wnbaBookLabels";
import { useNbaPlayerProfile } from "@/features/nba/hooks/useNbaPlayerProfile";
import { useNbaPropBoard } from "@/features/nba/hooks/useNbaPropBoard";
import { NBA_BOOK_CHIP_ORDER } from "@/features/nba/league/sortNbaPropBoard";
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
} from "@/features/nba/player/nbaPlayerProps";
import type { ApiNbaPlayerProfile } from "@/shared/lib/api";
import { excludeStartedPropRows, usePregameNow } from "@/shared/lib/pregameProps";
import { IconChevron } from "@/shared/ui/Icons";
import { OddsBookmakerLabel } from "@/shared/ui/OddsBookmakerLabel";
import { PlayerStatsHeader, type PlayerStatsView } from "@/shared/ui/PlayerStatsHeader";

const PAGE_SHELL = `w-full overflow-x-clip py-6 ${CHROME_PAGE_X} ${CHROME_GAMES_MAIN}`;
const COLUMN = `${NBA_GAME_WRAP} mx-auto w-full max-w-[860px]`;
const STAT_GRID =
  "grid grid-cols-5 gap-[13px] px-0 py-[13px] text-center";

type Profile = ApiNbaPlayerProfile;
type Game = Profile["games"][number];
type Averages = NonNullable<Profile["career"]>;
type SeasonLine = Profile["seasons"][number];
type SplitGroup = Profile["splits"][number];
type SplitLine = SplitGroup["rows"][number];
type ProfileTab = "overview" | "recents" | "stats" | "splits";
const LAST_FIVE = 5;
type HeaderStatKey = "ppg" | "rpg" | "apg";

const HEADER_STATS: { key: HeaderStatKey; label: string; spoken: string }[] = [
  { key: "ppg", label: "PPG", spoken: "points per game" },
  { key: "rpg", label: "RPG", spoken: "rebounds per game" },
  { key: "apg", label: "APG", spoken: "assists per game" },
];

function round1(value: number): number {
  return Number(value.toFixed(1));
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
        {HEADER_STATS.map((stat) => (
          <HeaderStatBox
            key={stat.key}
            label={stat.label}
            spoken={stat.spoken}
            value={plan.averages[stat.key]}
            career={plan.compareCareer ? profile.career?.[stat.key] : undefined}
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
  label,
  spoken,
  value,
  career,
  compareCareer,
}: {
  label: string;
  spoken: string;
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
      ? `${spoken} unavailable`
      : delta == null
        ? `${shown} ${spoken}`
        : delta > 0
          ? `${shown} ${spoken}, up ${oneDecimal(delta)} from career`
          : delta < 0
            ? `${shown} ${spoken}, down ${oneDecimal(Math.abs(delta))} from career`
            : `${shown} ${spoken}, unchanged from career`;
  return (
    <div
      aria-label={ariaLabel}
      className="min-w-0 flex-1 rounded-[12px] bg-c2 px-[6px] py-[9px] text-center text-c3"
    >
      <div aria-hidden="true">
        <div className="text-[14px] opacity-80">{label}</div>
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

function BackLink() {
  const navigate = useNavigate();
  return (
    <Link
      to="/nba/matchups"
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
  muted,
}: {
  value: string;
  label: string;
  ink: string;
  muted?: boolean;
}) {
  return (
    <div className="min-w-0 text-center">
      <div className={`text-[18px] tabular-nums ${ink}`}>{value}</div>
      <div className={`text-[14px] ${ink} ${muted ? "opacity-80" : "opacity-80"}`}>
        {label}
      </div>
    </div>
  );
}

function AveragesCard({
  title,
  averages,
  empty,
  teamColor,
}: {
  title: string;
  averages: Averages | null;
  empty: string;
  teamColor?: string;
}) {
  const ink = teamColor ? slabInk(teamColor) : "text-c3";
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
          {(
            [
              ["ppg", "PPG"],
              ["rpg", "RPG"],
              ["apg", "APG"],
              ["spg", "SPG"],
              ["bpg", "BPG"],
              ["mpg", "MPG"],
              ["fg_pct", "FG%"],
              ["fg3_pct", "3P%"],
              ["ft_pct", "FT%"],
              ["ts_pct", "TS%"],
            ] as const
          ).map(([key, label]) => (
            <StatCell
              key={key}
              value={oneDecimal(averages[key])}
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

function signed(value: number | null): string {
  if (value == null) return "—";
  const rounded = Math.round(value);
  return rounded > 0 ? `+${rounded}` : String(rounded);
}

function madeAtt(made: number | null, att: number | null): string {
  if (made == null || att == null) return "—";
  return `${Math.round(made)}/${Math.round(att)}`;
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

const ADVANCED_SEASON_COLUMNS = [
  ["gp", "GP", "Games played"],
  ["min", "MIN", "Minutes per game"],
  ["off_rtg", "OffRtg", "Points scored per 100 possessions"],
  ["def_rtg", "DefRtg", "Points allowed per 100 possessions"],
  ["net_rtg", "NetRtg", "Offensive rating minus defensive rating"],
  ["ast_pct", "AST%", "Percentage of teammate field goals the player assisted"],
  ["ast_to", "AST/TO", "Assists per turnover"],
  ["ast_ratio", "AST Ratio", "Assists per 100 possessions"],
  ["oreb_pct", "OREB%", "Offensive rebound percentage"],
  ["dreb_pct", "DREB%", "Defensive rebound percentage"],
  ["reb_pct", "REB%", "Rebound percentage"],
  ["to_ratio", "TO Ratio", "Turnovers per 100 possessions used"],
  ["efg_pct", "eFG%", "Effective field goal percentage"],
  ["ts_pct", "TS%", "True shooting percentage"],
  ["usg_pct", "USG%", "Usage percentage"],
  ["pace", "PACE", "Possessions per 48 minutes"],
  ["pie", "PIE", "Player impact estimate"],
] as const;

function advancedCell(row: SeasonLine, key: (typeof ADVANCED_SEASON_COLUMNS)[number][0]): string {
  if (key === "gp") return dash(row.advanced?.gp ?? row.gp);
  if (key === "min") return oneDecimal(row.advanced?.min ?? row.mpg);
  const value = row.advanced?.[key];
  if (value == null) return "—";
  return key === "ast_to" || key === "pace" ? value.toFixed(2) : oneDecimal(value);
}

function AdvancedSeasonTable({ seasons }: { seasons: SeasonLine[] }) {
  return (
    <div
      className="overflow-x-auto focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-c4"
      role="region"
      aria-label="Advanced season stats"
      tabIndex={0}
    >
      <table className="w-full min-w-[1500px] border-collapse text-center text-[18px] text-c3">
        <thead>
          <tr className="border-b border-line">
            <th
              scope="col"
              className="sticky left-0 z-10 bg-c2 px-[9px] py-[9px] text-[14px] font-medium"
            >
              <span className="opacity-80">Season</span>
            </th>
            {ADVANCED_SEASON_COLUMNS.map(([key, label, description]) => (
              <th
                key={key}
                scope="col"
                title={description}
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
              {ADVANCED_SEASON_COLUMNS.map(([key]) => (
                <td key={key} className="px-[9px] py-[9px] tabular-nums">
                  {advancedCell(row, key)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SeasonStats({ seasons }: { seasons: SeasonLine[] }) {
  const [view, setView] = useState<PlayerStatsView>("basic");
  if (seasons.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <PlayerStatsHeader view={view} onChange={setView} padded={false} />
        <p className="py-[13px] text-[18px] text-c3">Season stats unavailable</p>
      </section>
    );
  }
  const columns = [
    ["label", "Season"],
    ["team_abbrev", "Team"],
    ["gp", "GP"],
    ["ppg", "PPG"],
    ["rpg", "RPG"],
    ["apg", "APG"],
    ["spg", "SPG"],
    ["bpg", "BPG"],
    ["mpg", "MPG"],
    ["fg_pct", "FG%"],
    ["fg3_pct", "3P%"],
    ["ft_pct", "FT%"],
    ["ts_pct", "TS%"],
  ] as const;
  return (
    <section className="overflow-clip rounded-[16px] border border-line bg-c2">
      <PlayerStatsHeader view={view} onChange={setView} />
      {view === "advanced" ? (
        <AdvancedSeasonTable seasons={seasons} />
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
                <tr key={`${row.label}-${row.team_abbrev ?? ""}`} className="border-b border-line last:border-b-0">
                  {columns.map(([key]) => (
                    <td
                      key={key}
                      className={`px-[9px] py-[9px] tabular-nums ${
                        key === "label" || key === "team_abbrev" ? "whitespace-nowrap" : ""
                      }`}
                    >
                      {key === "label" || key === "team_abbrev" || key === "gp"
                        ? dash(row[key])
                        : oneDecimal(row[key])}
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

const SPLIT_COLUMNS = [
  ["gp", "GP"],
  ["mpg", "MIN"],
  ["ppg", "PTS"],
  ["rpg", "REB"],
  ["apg", "AST"],
  ["spg", "STL"],
  ["bpg", "BLK"],
  ["fgm", "FGM"],
  ["fga", "FGA"],
  ["fg_pct", "FG%"],
  ["fg3m", "3PM"],
  ["fg3a", "3PA"],
  ["fg3_pct", "3P%"],
  ["ftm", "FTM"],
  ["fta", "FTA"],
  ["ft_pct", "FT%"],
  ["ts_pct", "TS%"],
  ["oreb", "OREB"],
  ["dreb", "DREB"],
  ["tov", "TOV"],
  ["pf", "PF"],
] as const;

function SplitTables({ splits }: { splits: SplitGroup[] }) {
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
            <table className="w-full min-w-[1100px] border-collapse text-center text-[18px] text-c3">
              <thead>
                <tr className="border-b border-line">
                  <th
                    scope="col"
                    className="px-[9px] py-[9px] text-left text-[14px] font-medium opacity-80"
                  >
                    <span className="sr-only">Split</span>
                  </th>
                  {SPLIT_COLUMNS.map(([key, label]) => (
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
                    {SPLIT_COLUMNS.map(([key]) => (
                      <td key={key} className="px-[9px] py-[9px] tabular-nums">
                        {splitCell(row, key)}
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

function splitCell(row: SplitLine, key: (typeof SPLIT_COLUMNS)[number][0]): string {
  if (key === "gp") return dash(row.gp);
  return oneDecimal(row[key]);
}

const LOG_COLUMNS = [
  ["date", "Date"],
  ["opp", "Opp"],
  ["result", "Result"],
  ["min", "MIN"],
  ["pts", "PTS"],
  ["reb", "REB"],
  ["ast", "AST"],
  ["stl", "STL"],
  ["blk", "BLK"],
  ["tov", "TOV"],
  ["pf", "PF"],
  ["fg", "FG"],
  ["fg3", "3P"],
  ["ft", "FT"],
  ["plus_minus", "+/-"],
] as const;

function logCell(game: Game, key: (typeof LOG_COLUMNS)[number][0]): string {
  if (key === "date") return formatLogDate(game.date);
  if (key === "opp") {
    const side = game.home_away === "home" ? "vs" : "at";
    return game.opp ? `${side} ${game.opp}` : "—";
  }
  if (key === "result") return scoreText(game);
  if (key === "min") return game.min == null ? "—" : String(Math.round(game.min));
  if (key === "fg") return madeAtt(game.fgm, game.fga);
  if (key === "fg3") return madeAtt(game.fg3m, game.fg3a);
  if (key === "ft") return madeAtt(game.ftm, game.fta);
  if (key === "plus_minus") return signed(game.plus_minus);
  return dash(game[key]);
}

const AVERAGE_COLUMNS = [
  ["ppg", "PPG"],
  ["rpg", "RPG"],
  ["apg", "APG"],
  ["spg", "SPG"],
  ["bpg", "BPG"],
  ["mpg", "MPG"],
  ["fg_pct", "FG%"],
  ["fg3_pct", "3P%"],
  ["ft_pct", "FT%"],
  ["ts_pct", "TS%"],
] as const;

function RecentsAverages({
  season,
  l10,
}: {
  season: Averages | null;
  l10: Averages | null;
}) {
  if (!season && !l10) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <p className="py-[13px] text-[18px] text-c3">No games this season</p>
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
              {AVERAGE_COLUMNS.map(([key, label]) => (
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
                {AVERAGE_COLUMNS.map(([key]) => (
                  <td key={key} className="px-[9px] py-[9px] tabular-nums">
                    {averages ? oneDecimal(averages[key]) : "—"}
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
  return (
    <div className="flex flex-col gap-[13px]">
      <RecentsAverages season={profile.season} l10={profile.l10} />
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
            <table className="w-full min-w-[860px] border-collapse text-center text-[18px] text-c3">
              <thead>
                <tr className="border-b border-line">
                  {LOG_COLUMNS.map(([key, label]) => (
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
                {profile.games.map((game, index) => (
                  <tr
                    key={`${game.date}-${game.opp}-${index}`}
                    className="border-b border-line last:border-b-0"
                  >
                    {LOG_COLUMNS.map(([key]) => (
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
  const board = useNbaPropBoard(book);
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

function ProfileBody({ profile }: { profile: Profile }) {
  const color = brighterTeamColor(
    resolveNbaTeamColor(
      profile.team_abbrev ?? "",
      profile.team_color ?? "#1e1c16",
    ),
    profile.team_alternate_color,
  );
  const ink = slabInk(color);
  const teamLabel =
    profile.team_name ||
    (profile.team_abbrev ? nbaTeamName(profile.team_abbrev, profile.team_abbrev) : "");
  const latest = profile.games[0] ?? null;
  const bio = profile.bio;
  const positionLine = headerPositionLine(bio);
  const showBoxes = headerStatPlan(profile) != null;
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
            <NbaHeaderTeamLogo teamAbbrev={profile.team_abbrev} />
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
        <SeasonStats seasons={profile.seasons ?? []} />
      ) : tab === "splits" ? (
        <SplitTables splits={profile.splits ?? []} />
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
            title={`${profile.season?.label ?? "2026-27"} Regular Season`}
            averages={profile.season}
            empty="No games this season"
            teamColor={color}
          />
          <AveragesCard
            title="Career Regular Season"
            averages={profile.career}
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
                    {latest.opp && nbaTeamLogoUrl(latest.opp) ? (
                      <img
                        src={nbaTeamLogoUrl(latest.opp)!}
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
                {(
                  [
                    [latest.min == null ? "—" : String(Math.round(latest.min)), "MIN"],
                    [dash(latest.pts), "PTS"],
                    [
                      latest.reb == null
                        ? "—"
                        : `${Math.round(latest.reb)} (${Math.round(latest.oreb ?? 0)})`,
                      "REB (O)",
                    ],
                    [dash(latest.ast), "AST"],
                    [dash(latest.stl), "STL"],
                    [dash(latest.blk), "BLK"],
                    [signed(latest.plus_minus), "+/-"],
                    [dash(latest.tov), "TOV"],
                    [dash(latest.pf), "PF"],
                    [madeAtt(latest.fgm, latest.fga), "FG"],
                    [madeAtt(latest.fg3m, latest.fg3a), "3P"],
                    [madeAtt(latest.ftm, latest.fta), "FT"],
                    [oneDecimal(latest.ts_pct), "TS%"],
                  ] as const
                ).map(([value, label]) => (
                  <div key={label} className="min-w-[3.5rem] text-center">
                    <div className="text-[18px] tabular-nums text-c3">{value}</div>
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
                        {game.opp && nbaTeamLogoUrl(game.opp) ? (
                          <img
                            src={nbaTeamLogoUrl(game.opp)!}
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
                      {(
                        [
                          ["MIN", game.min == null ? null : Math.round(game.min)],
                          ["PTS", game.pts],
                          ["REB", game.reb],
                          ["AST", game.ast],
                        ] as const
                      ).map(([label, value]) => (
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

export function NbaPlayerProfilePage() {
  const { playerSlug } = useParams<{ playerSlug: string }>();
  const query = useNbaPlayerProfile(playerSlug);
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
