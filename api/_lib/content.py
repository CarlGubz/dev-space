"""Loads and validates the shared portfolio content file.

The same JSON file is imported by the Next.js front end, so it is the single
source of truth for everything shown on the site and served by the API.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .models import Portfolio

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "portfolio.json"


@lru_cache(maxsize=1)
def load_portfolio() -> Portfolio:
    with DATA_PATH.open(encoding="utf-8") as fh:
        raw = json.load(fh)
    return Portfolio.model_validate(raw)
