import type { ApiNflGameDetail } from "@/shared/lib/api";
import { brighterTeamColor } from "@/shared/lib/brighterTeamColor";
import { pairMatchupColors } from "@/shared/lib/pairMatchupColors";
import {
  nflTeamSecondaryColor,
  resolveNflTeamColor,
} from "../league/nflTeamColors";
import type { NflGameDetail } from "./types";

function nflColorOptions(
  team: ApiNflGameDetail["away"],
  preferred: string,
): Array<string | null> {
  return [
    preferred,
    team.color,
    team.alternate_color ?? null,
    resolveNflTeamColor(team.abbrev, team.color),
    nflTeamSecondaryColor(team.abbrev),
  ];
}

export function mapNflGameDetail(data: ApiNflGameDetail): NflGameDetail {
  const awayPreferred = brighterTeamColor(
    data.away.color,
    data.away.alternate_color ?? null,
  );
  const homePreferred = brighterTeamColor(
    data.home.color,
    data.home.alternate_color ?? null,
  );
  const paired = pairMatchupColors({
    away: {
      preferred: awayPreferred,
      options: nflColorOptions(data.away, awayPreferred),
    },
    home: {
      preferred: homePreferred,
      options: nflColorOptions(data.home, homePreferred),
    },
  });

  return {
    espnEventId: data.espn_event_id,
    league: "nfl",
    status: data.status,
    statusLabel: data.status_label,
    gameDate: data.game_date,
    kickoff: data.kickoff ?? null,
    venue: data.venue,
    venueCity: data.venue_city,
    venueState: data.venue_state,
    broadcast: data.broadcast,
    officials: data.officials
      ? data.officials.map((official) => ({
          name: official.name,
          order: official.order,
          position: official.position ?? null,
        }))
      : null,
    away: {
      id: data.away.id,
      abbrev: data.away.abbrev,
      name: data.away.name,
      score: data.away.score,
      color: paired.away,
      alternateColor: data.away.alternate_color ?? null,
      logoUrl: data.away.logo_url,
      record: data.away.record ?? null,
      last5: data.away.last_5 ?? null,
    },
    home: {
      id: data.home.id,
      abbrev: data.home.abbrev,
      name: data.home.name,
      score: data.home.score,
      color: paired.home,
      alternateColor: data.home.alternate_color ?? null,
      logoUrl: data.home.logo_url,
      record: data.home.record ?? null,
      last5: data.home.last_5 ?? null,
    },
    lineScore: data.line_score
      ? {
          periods: data.line_score.periods,
          away: data.line_score.away,
          home: data.line_score.home,
        }
      : null,
    situation: data.situation
      ? {
          possessionTeamId: data.situation.possession_team_id ?? null,
          down: data.situation.down ?? null,
          distance: data.situation.distance ?? null,
          yardLine: data.situation.yard_line ?? null,
          yardsToEndzone: data.situation.yards_to_endzone ?? null,
          downDistanceText: data.situation.down_distance_text ?? null,
          possessionText: data.situation.possession_text ?? null,
          lastPlayText: data.situation.last_play_text ?? null,
        }
      : null,
    lastPlayText: data.last_play_text,
    scoringPlays: data.scoring_plays.map((play) => ({
      id: play.id,
      teamId: play.team_id ?? null,
      text: play.text,
      period: play.period,
      clock: play.clock,
      awayScore: play.away_score,
      homeScore: play.home_score,
    })),
    drives: data.drives.map((drive) => ({
      id: drive.id,
      teamId: drive.team_id ?? null,
      description: drive.description,
      result: drive.result,
      yards: drive.yards ?? null,
      plays: drive.plays ?? null,
      timeElapsed: drive.time_elapsed ?? null,
      isScore: drive.is_score,
      isCurrent: drive.is_current,
    })),
    winProbability: data.win_probability
      ? {
          homeWinPct: data.win_probability.home_win_pct,
          timeline: data.win_probability.timeline.map((point) => ({
            id: point.id,
            period: point.period,
            clock: point.clock,
            awayScore: point.away_score,
            homeScore: point.home_score,
            awayWinPct: point.away_win_pct,
            homeWinPct: point.home_win_pct,
            teamId: point.team_id ?? null,
          })),
        }
      : null,
    boxScore: data.box_score
      ? {
          away: data.box_score.away.map((group) => ({
            name: group.name,
            columns: group.columns,
            athletes: group.athletes.map((athlete) => ({
              name: athlete.name,
              espnAthleteId: athlete.espn_athlete_id ?? null,
              headshotUrl: athlete.headshot_url ?? null,
              stats: athlete.stats,
            })),
          })),
          home: data.box_score.home.map((group) => ({
            name: group.name,
            columns: group.columns,
            athletes: group.athletes.map((athlete) => ({
              name: athlete.name,
              espnAthleteId: athlete.espn_athlete_id ?? null,
              headshotUrl: athlete.headshot_url ?? null,
              stats: athlete.stats,
            })),
          })),
        }
      : null,
    teamStats: data.team_stats.map((stat) => ({
      key: stat.key,
      label: stat.label,
      awayValue: stat.away_value,
      homeValue: stat.home_value,
    })),
    matchupPrediction: data.matchup_prediction
      ? {
          awayWinPct: data.matchup_prediction.away_win_pct,
          homeWinPct: data.matchup_prediction.home_win_pct,
          sourceLabel: data.matchup_prediction.source_label,
        }
      : null,
    projectedStarters: data.projected_starters
      ? {
          note: data.projected_starters.note,
          away: data.projected_starters.away.map((starter) => ({
            jersey: starter.jersey ?? null,
            name: starter.name,
            position: starter.position ?? null,
            gtd: starter.gtd,
          })),
          home: data.projected_starters.home.map((starter) => ({
            jersey: starter.jersey ?? null,
            name: starter.name,
            position: starter.position ?? null,
            gtd: starter.gtd,
          })),
        }
      : null,
    seasonTeamStats: data.season_team_stats
      ? {
          away: mapSeasonLine(data.season_team_stats.away),
          home: mapSeasonLine(data.season_team_stats.home),
        }
      : null,
    gameLeaders: data.game_leaders
      ? {
          leaders: data.game_leaders.leaders.map((card) => ({
            key: card.key,
            label: card.label,
            rank: card.rank ?? null,
            value: card.value,
            playerId: card.player_id,
            name: card.name,
            lastName: card.last_name,
            teamAbbrev: card.team_abbrev,
            side: card.side,
            headshotUrl: card.headshot_url ?? null,
          })),
        }
      : null,
    hotStreaks:
      "hot_streaks" in data && data.hot_streaks
        ? {
            players: data.hot_streaks.players.map((player) => ({
              stat: player.stat,
              label: player.label,
              playerId: player.player_id ?? null,
              playerKey: player.player_key,
              name: player.name,
              teamAbbrev: player.team_abbrev,
              side: player.side,
              headshotUrl: player.headshot_url ?? null,
              last3Avg: player.last3_avg,
              seasonAvg: player.season_avg,
              diff: player.diff,
              games: player.games,
            })),
          }
        : null,
    injuries: data.injuries
      ? {
          away: data.injuries.away.map((injury) => ({
            name: injury.name,
            position: injury.position ?? null,
            status: injury.status,
            detail: injury.detail ?? null,
          })),
          home: data.injuries.home.map((injury) => ({
            name: injury.name,
            position: injury.position ?? null,
            status: injury.status,
            detail: injury.detail ?? null,
          })),
        }
      : null,
    fetchedAt: data.fetched_at,
  };
}

function mapSeasonLine(
  line: NonNullable<ApiNflGameDetail["season_team_stats"]>["away"],
) {
  return {
    pts: line.pts ?? null,
    ypg: line.ypg ?? null,
    passYpg: line.pass_ypg ?? null,
    rushYpg: line.rush_ypg ?? null,
    ptsAllowed: line.pts_allowed ?? null,
    ypgAllowed: line.ypg_allowed ?? null,
    passYpgAllowed: line.pass_ypg_allowed ?? null,
    rushYpgAllowed: line.rush_ypg_allowed ?? null,
    ptsRank: line.pts_rank ?? null,
    ypgRank: line.ypg_rank ?? null,
    passYpgRank: line.pass_ypg_rank ?? null,
    rushYpgRank: line.rush_ypg_rank ?? null,
    ptsAllowedRank: line.pts_allowed_rank ?? null,
    ypgAllowedRank: line.ypg_allowed_rank ?? null,
    passYpgAllowedRank: line.pass_ypg_allowed_rank ?? null,
    rushYpgAllowedRank: line.rush_ypg_allowed_rank ?? null,
  };
}
