import type { ApiNflGameDetail } from "@/shared/lib/api";
import type { NflGameDetail } from "./types";

export function mapNflGameDetail(data: ApiNflGameDetail): NflGameDetail {
  return {
    espnEventId: data.espn_event_id,
    league: "nfl",
    status: data.status,
    statusLabel: data.status_label,
    gameDate: data.game_date,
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
      color: data.away.color,
      logoUrl: data.away.logo_url,
      record: data.away.record ?? null,
    },
    home: {
      id: data.home.id,
      abbrev: data.home.abbrev,
      name: data.home.name,
      score: data.home.score,
      color: data.home.color,
      logoUrl: data.home.logo_url,
      record: data.home.record ?? null,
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
    fetchedAt: data.fetched_at,
  };
}
