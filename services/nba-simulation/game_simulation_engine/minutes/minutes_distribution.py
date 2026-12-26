"""Out-of-sample minute-error distributions for game simulation."""

import sys
import types
from pathlib import Path
from typing import NamedTuple

import joblib
import numpy as np
import pandas as pd
from game_simulation_engine.minutes.minutes_report import BUCKET_EDGES, BUCKET_NAMES
from game_simulation_engine.minutes.rotations_helper import scale_minutes_array

ROOT = Path(__file__).resolve().parents[2]


class MinutesPlan(NamedTuple):
    """One rotation, checked and unpacked once so each game draws from arrays."""

    projected: np.ndarray
    starter: np.ndarray
    pools: tuple
    caps: np.ndarray | None
    play_prob: np.ndarray | None


class MinutesDistribution:
    """Sample regulation minutes from walk-forward model residuals."""

    SAVED_PATH = ROOT / "models" / "saved_models" / "xgb_minutes_errors.joblib"
    REQUIRED_COLUMNS = {"game_date", "min", "pred", "starting"}

    def __init__(
        self,
        pools,
        pool_counts,
        as_of,
        n_player_games,
        min_pool_size=30,
    ):
        self.pools = pools
        self.pool_counts = pool_counts
        self.as_of = as_of
        self.n_player_games = n_player_games
        self.min_pool_size = min_pool_size

    @classmethod
    def from_predictions(cls, rows, min_pool_size=30):
        """Build residual pools from out-of-sample prediction rows."""
        missing = cls.REQUIRED_COLUMNS - set(rows.columns)
        if missing:
            raise ValueError(f"prediction rows missing columns: {sorted(missing)}")
        if min_pool_size < 1:
            raise ValueError("min_pool_size must be positive")

        data = rows.dropna(subset=list(cls.REQUIRED_COLUMNS)).copy()
        if data.empty:
            raise ValueError("no complete prediction rows")
        data["role"] = np.where(data["starting"].astype(bool), "starter", "bench")
        data["bucket"] = pd.cut(
            data["pred"],
            bins=BUCKET_EDGES,
            labels=BUCKET_NAMES,
            right=False,
        ).astype(str)
        data["error"] = data["min"] - data["pred"]

        pools = {}
        pool_counts = {}
        for (role, bucket), group in data.groupby(["role", "bucket"], observed=True):
            values = group["error"].to_numpy(dtype=float)
            pools[(role, bucket)] = values
            pool_counts[f"{role}|{bucket}"] = len(values)
        for bucket, group in data.groupby("bucket", observed=True):
            pools[(None, bucket)] = group["error"].to_numpy(dtype=float)
        for role, group in data.groupby("role", observed=True):
            pools[(role, None)] = group["error"].to_numpy(dtype=float)
        pools[(None, None)] = data["error"].to_numpy(dtype=float)

        return cls(
            pools=pools,
            pool_counts=pool_counts,
            as_of=pd.to_datetime(data["game_date"]).max(),
            n_player_games=len(data),
            min_pool_size=min_pool_size,
        )

    @staticmethod
    def bucket(predicted_minutes):
        """Return the configured bucket for one minute projection."""
        position = np.searchsorted(
            np.asarray(BUCKET_EDGES[1:-1], dtype=float),
            predicted_minutes,
            side="right",
        )
        return BUCKET_NAMES[position]

    def sample_error(self, starter, predicted_minutes, rng):
        """Draw one residual, with fallbacks for sparse role-bucket cells."""
        return float(rng.choice(self._pool(starter, predicted_minutes)))

    def _pool(self, starter, predicted_minutes):
        role = "starter" if bool(starter) else "bench"
        bucket = self.bucket(predicted_minutes)
        candidates = [
            self.pools.get((role, bucket)),
            self.pools.get((None, bucket)),
            self.pools.get((role, None)),
            self.pools[(None, None)],
        ]
        return next(
            values
            for values in candidates
            if values is not None and len(values) >= self.min_pool_size
        )

    def sample(self, rotation, rng, script_sd=0.0):
        """Sample one bounded 240-minute regulation allocation.

        An optional ``play_prob`` column is each player's chance of playing at
        all. The residual pools hold only games a player appeared in, so they
        carry no did-not-play risk of their own.

        ``script_sd`` is the SD, in minutes, of one shared game-script draw per
        team: starters all gain it and the bench loses it, so a blowout moves
        the whole starting five together. Independent residuals cannot do this.
        The default 0 keeps the old behaviour. Fit it with minutes_check.script_check.
        """
        plan = self.plan(rotation)
        return pd.Series(self.draw(plan, rng, script_sd), index=rotation.index)

    def plan(self, rotation):
        """Check one rotation and unpack it for draw."""
        required = {"proj_min", "starter"}
        missing = required - set(rotation.columns)
        if missing:
            raise ValueError(f"rotation missing columns: {sorted(missing)}")
        if not rotation.index.is_unique:
            raise ValueError("rotation player_id index must be unique")
        if len(rotation) < 5:
            raise ValueError("rotation needs at least five players")

        projected = pd.to_numeric(rotation["proj_min"], errors="raise")
        if not np.isfinite(projected).all() or (projected < 0).any():
            raise ValueError("proj_min must contain finite nonnegative values")
        starter = rotation["starter"].astype(bool).to_numpy()
        caps = None
        if "min_cap" in rotation.columns:
            caps = pd.to_numeric(rotation["min_cap"], errors="coerce").to_numpy(dtype=float)
        play_prob = None
        if "play_prob" in rotation.columns:
            chances = pd.to_numeric(rotation["play_prob"], errors="raise")
            if not chances.between(0, 1).all():
                raise ValueError("play_prob must be between 0 and 1")
            play_prob = chances.to_numpy(dtype=float)
        values = projected.to_numpy(dtype=float)
        pools = tuple(self._pool(s, p) for s, p in zip(starter, values))
        return MinutesPlan(values, starter, pools, caps, play_prob)

    def draw(self, plan, rng, script_sd=0.0):
        """One allocation in the plan's player order. See sample."""
        projected = plan.projected
        dressed = self._draw_dressed(plan.play_prob, len(projected), rng)
        errors = np.array([rng.choice(pool) for pool in plan.pools])
        shift = np.zeros(len(projected))
        if script_sd > 0:
            starter = plan.starter
            bench = ~starter & (projected > 0)
            if starter.any() and bench.any():
                z = rng.normal(0.0, script_sd)
                shift = np.where(starter, z, 0.0) - np.where(
                    bench, z * starter.sum() / bench.sum(), 0.0
                )
        sampled = np.minimum(np.maximum(projected + errors + shift, 0.0), 48.0)
        if plan.caps is not None:
            sampled = np.where(
                np.isnan(plan.caps), sampled, np.minimum(sampled, plan.caps)
            )
        sampled[~dressed] = 0.0

        if (sampled > 0).sum() < 5:
            for index in np.argsort(-projected, kind="stable"):
                if not dressed[index]:
                    continue
                if sampled[index] <= 0:
                    sampled[index] = 1.0
                if (sampled > 0).sum() == 5:
                    break
        return scale_minutes_array(sampled, total=240.0, cap=48.0, caps=plan.caps)

    def summary(self, rotation, n=10_000, seed=None, over=(), script_sd=0.0):
        """Each player's regulation-minute distribution over `n` draws of sample.

        Returns one row per player: projection, mean, sd, 10th/50th/90th
        percentiles and the chance of not playing. Each value in `over` adds a
        ``p_over_<line>`` column, the chance of playing more than that line.
        """
        if n < 1:
            raise ValueError("n must be at least 1")
        rng = np.random.default_rng(seed)
        plan = self.plan(rotation)
        draws = np.vstack([self.draw(plan, rng, script_sd) for _ in range(n)])
        p10, p50, p90 = np.percentile(draws, [10, 50, 90], axis=0)
        table = pd.DataFrame(
            {
                "proj_min": rotation["proj_min"].to_numpy(dtype=float),
                "mean": draws.mean(axis=0),
                "sd": draws.std(axis=0),
                "p10": p10,
                "p50": p50,
                "p90": p90,
                "p_dnp": (draws == 0).mean(axis=0),
            },
            index=rotation.index,
        )
        for line in over:
            table[f"p_over_{line}"] = (draws > line).mean(axis=0)
        return table

    @staticmethod
    def _draw_dressed(play_prob, size, rng):
        """True for players who play this simulation. Everyone, without play_prob."""
        if play_prob is None:
            return np.ones(size, dtype=bool)
        dressed = rng.random(size) < play_prob
        if dressed.sum() < 5:
            # A team always fields five, so the likeliest scratches suit up.
            scratched = np.flatnonzero(~dressed)
            likeliest = scratched[np.argsort(-play_prob[scratched], kind="stable")]
            dressed[likeliest[: 5 - dressed.sum()]] = True
        return dressed

    def save(self, path=None):
        """Persist the grouped residual artifact."""
        path = self.SAVED_PATH if path is None else Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, path)
        return path

    @classmethod
    def load(cls, path=None):
        """Load a persisted residual artifact."""
        path = cls.SAVED_PATH if path is None else Path(path)
        # Saved files name this class under simulator, its package before the rename.
        legacy = "simulator.minutes.minutes_distribution"
        for name in ("simulator", "simulator.minutes"):
            sys.modules.setdefault(name, types.ModuleType(name))
        sys.modules[legacy] = sys.modules[__name__]
        artifact = joblib.load(path)
        if not isinstance(artifact, cls):
            raise TypeError(f"{path} does not contain a MinutesDistribution")
        return artifact