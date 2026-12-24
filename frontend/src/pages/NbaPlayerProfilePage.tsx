import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CHROME_GAMES_MAIN, CHROME_PAGE_X } from "@/app/layouts/chrome";
import { GamesPageFrame } from "@/app/layouts/GamesPageFrame";
import { NBA_GAME_WRAP } from "@/features/basketball/game/nbaGameLayout";
import { slabInk } from "@/features/basketball/game/WnbaPlayFeed";
import { resolveNbaTeamColor } from "@/features/basketball/league/nbaTeamColors";
import { nbaTeamLogoUrl } from "@/features/nba/league/nbaTeamLogos";
import { nbaTeamName } from "@/features/basketball/league/nbaTeamNames";
import { useNbaPlayerProfile } from "@/features/nba/hooks/useNbaPlayerProfile";
import {
  dash,
  formatBioDate,
  formatGameDate,
  formatLogDate,
  oneDecimal,
} from "@/features/nba/player/nbaPlayerDates";
import type { ApiNbaPlayerProfile } from "@/shared/lib/api";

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
type ProfileTab = "overview" | "stats" | "splits";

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

function SeasonStats({ seasons }: { seasons: SeasonLine[] }) {
  if (seasons.length === 0) {
    return (
      <section className="overflow-clip rounded-[16px] border border-line bg-c2 px-[13px] py-[9px]">
        <h2 className="font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
          Career averages
        </h2>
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
      <h2 className="px-[13px] py-[9px] font-[family-name:var(--font-ui)] text-[18px] font-semibold leading-[1.2] tracking-normal text-c3">
        Career averages
      </h2>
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

function ProfileBody({ profile }: { profile: Profile }) {
  const color = resolveNbaTeamColor(profile.team_abbrev ?? "", "#1e1c16");
  const ink = slabInk(color);
  const teamLabel =
    profile.team_name ||
    (profile.team_abbrev ? nbaTeamName(profile.team_abbrev, profile.team_abbrev) : "");
  const latest = profile.games[0] ?? null;
  const bio = profile.bio;
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab");
  const tab: ProfileTab =
    requested === "stats" || requested === "splits" ? requested : "overview";

  function selectTab(next: ProfileTab) {
    const search = new URLSearchParams(params);
    if (next === "overview") search.delete("tab");
    else search.set("tab", next);
    setParams(search, { replace: true });
  }

  return (
    <>
      <header
        className={`relative overflow-clip ${ink} @max-[647px]/game:-mx-4 @max-[647px]/game:min-h-[220px] @max-[647px]/game:rounded-none @max-[647px]/game:lg:ml-0 @max-[647px]/game:lg:-mr-6 @min-[648px]/game:h-[157px] @min-[648px]/game:rounded-[16px] @min-[648px]/game:border @min-[648px]/game:border-line`}
        style={{ backgroundColor: color }}
      >
        <div className="flex min-h-[220px] flex-col items-center pb-[144px] @min-[648px]/game:h-full @min-[648px]/game:min-h-0 @min-[648px]/game:flex-row @min-[648px]/game:items-center @min-[648px]/game:pb-0">
          <Headshot
            name={profile.name}
            url={profile.headshot_url}
            className="absolute bottom-0 left-1/2 h-[144px] w-[200px] -translate-x-1/2 object-cover object-top @min-[648px]/game:static @min-[648px]/game:ml-[13px] @min-[648px]/game:translate-x-0 @min-[648px]/game:self-end"
          />
          <div className="flex w-full min-w-0 flex-col items-center px-[13px] pt-[18px] @min-[648px]/game:ml-[13px] @min-[648px]/game:w-auto @min-[648px]/game:flex-row @min-[648px]/game:items-center @min-[648px]/game:gap-[13px] @min-[648px]/game:px-0 @min-[648px]/game:pt-0 @min-[648px]/game:pr-[13px]">
            <h1 className="text-center font-[family-name:var(--font-ui)] text-[36px] font-semibold leading-tight tracking-normal @min-[648px]/game:text-left">
              {profile.name}
            </h1>
            {teamLabel ? (
              <span className="absolute bottom-[13px] left-[13px] inline-flex h-[30px] items-center rounded-full bg-c3 px-[11px] text-[18px] text-c1 @min-[648px]/game:static">
                {teamLabel}
              </span>
            ) : null}
          </div>
        </div>
      </header>

      <ProfileTabs tab={tab} onSelect={selectTab} />

      {tab === "stats" ? (
        <SeasonStats seasons={profile.seasons ?? []} />
      ) : tab === "splits" ? (
        <SplitTables splits={profile.splits ?? []} />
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
                {profile.games.map((game, index) => (
                  <li
                    key={`${game.date}-${game.opp}-${index}`}
                    className={`flex min-h-[74px] items-center gap-2 px-[13px] ${
                      index < profile.games.length - 1 ? "border-b border-line" : ""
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
            <div className="h-[157px] animate-pulse rounded-[16px] bg-c2 @max-[647px]/game:h-[220px] @max-[647px]/game:rounded-none" />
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
