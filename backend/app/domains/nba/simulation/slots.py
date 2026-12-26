"""Shared simulation slots. User runs and precompute take the same two slots."""

from __future__ import annotations

import asyncio

SIM_SLOTS = asyncio.Semaphore(2)
