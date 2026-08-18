"""
Selectors' Benchmark Config.
Single source of truth for benchmark latency constraints.
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import config

LATENCY_BUDGET_MS = 50.0
TOP_K_DEFAULT = 5
