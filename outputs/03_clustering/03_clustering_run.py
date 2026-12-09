#!/usr/bin/env python3
"""Runner reproduksi Stage 3 clustering.

Jalankan dari root repo atau langsung:
    python3 outputs/03_clustering/03_clustering_run.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai.src.clustering.train_cluster import run_clustering_from_disk


if __name__ == "__main__":
    run_clustering_from_disk()
