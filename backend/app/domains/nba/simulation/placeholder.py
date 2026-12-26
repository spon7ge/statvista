"""Sample engine: season rates scaled by minutes, optional score target."""

from __future__ import annotations

import numpy as np

from app.domains.nba.simulation.engine import GameSetup, SimulationRuns

_STATS = ("points", "rebounds", "assists", "threes")


class PlaceholderEngine:
    name = "placeholder"
    version = "1"
    is_placeholder = True
    stats = _STATS
    supports_score_target = True
    uses_market_lines = False
    default_runs = 10_000
    data_date = None
    data_stale = False

    def simulate(self, setup: GameSetup, runs: int, seed: int) -> SimulationRuns:
        rng = np.random.default_rng(seed)
        n_players = len(setup.players)
        stats = np.zeros((runs, n_players, len(_STATS)), dtype=np.int16)
        for index, player in enumerate(setup.players):
            if player.minutes <= 0:
                continue
            scale = player.minutes / max(player.season_minutes, 1.0)
            for col, key in enumerate(_STATS):
                mean = max(0.0, float(player.season.get(key, 0.0)) * scale)
                draw = rng.normal(mean, max(0.75, mean ** 0.5), size=runs)
                stats[:, index, col] = np.clip(np.rint(draw), 0, 80).astype(np.int16)
            stats[:, index, 3] = np.minimum(stats[:, index, 3], stats[:, index, 0] // 3 + 1)
        scores = _scores_from_points(setup, stats)
        if setup.score_target is not None:
            scores, stats = _fit_score_target(setup, stats, scores, setup.score_target)
        return SimulationRuns(
            team_score=scores.astype(np.int16),
            player_stats=stats,
            player_keys=tuple(player.key for player in setup.players),
            stats=_STATS,
        )


def _scores_from_points(setup: GameSetup, stats: np.ndarray) -> np.ndarray:
    scores = np.zeros((stats.shape[0], 2), dtype=np.int32)
    for index, player in enumerate(setup.players):
        scores[:, 0 if player.team == "away" else 1] += stats[:, index, 0]
    return scores


def _fit_score_target(setup, stats, scores, target):
    target_home = (target.total + target.home_margin) / 2
    target_away = (target.total - target.home_margin) / 2
    fitted = scores.astype(np.float64)
    fitted[:, 0] = fitted[:, 0] - fitted[:, 0].mean() + target_away
    fitted[:, 1] = fitted[:, 1] - fitted[:, 1].mean() + target_home
    fitted = np.clip(np.rint(fitted), 70, 160)
    # One-point nudges land the averages inside 0.5 without rewriting every run.
    for _ in range(8):
        margin = fitted[:, 1] - fitted[:, 0]
        total = fitted.sum(axis=1)
        if abs(margin.mean() - target.home_margin) > 0.05:
            fitted[:, 1] += 1 if margin.mean() < target.home_margin else -1
        if abs(total.mean() - target.total) > 0.05:
            bump = 1 if total.mean() < target.total else -1
            fitted[:, 0] += bump
            fitted[:, 1] += bump
        fitted = np.clip(fitted, 70, 160)
    fitted_i = fitted.astype(np.int32)
    new_stats = stats.copy()
    for side, column in (("away", 0), ("home", 1)):
        indexes = [i for i, player in enumerate(setup.players) if player.team == side]
        new_stats = _rescale_points(new_stats, indexes, fitted_i[:, column])
    return fitted_i, new_stats


def _rescale_points(stats: np.ndarray, indexes: list[int], target: np.ndarray) -> np.ndarray:
    if not indexes:
        return stats
    raw = stats[:, indexes, 0].astype(np.int32)
    totals = raw.sum(axis=1)
    out = stats.copy()
    for run in range(stats.shape[0]):
        want = int(target[run])
        have = int(totals[run])
        if have <= 0:
            share = np.full(len(indexes), want // len(indexes), dtype=np.int32)
            share[: want % len(indexes)] += 1
        else:
            scaled = raw[run] * (want / have)
            share = np.floor(scaled).astype(np.int32)
            leftover = want - int(share.sum())
            order = np.argsort(-(scaled - share))
            for i in range(abs(leftover)):
                share[order[i % len(indexes)]] += 1 if leftover > 0 else -1
            share = np.clip(share, 0, None)
            drift = want - int(share.sum())
            share[0] += drift
        for offset, player_index in enumerate(indexes):
            out[run, player_index, 0] = max(0, int(share[offset]))
            out[run, player_index, 3] = min(
                out[run, player_index, 3], out[run, player_index, 0]
            )
    return out
