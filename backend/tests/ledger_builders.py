"""Whole ledgers for tests that are only about a few of their fields.

A run always writes most of its ledger, so run_ledger requires it. Here a test
names the fields it is about, and the rest say that nothing happened.
"""

from typing import Any

from backend.app.services.theses.run_ledger import RunLedger, StrategyPlan


def make_plan(**fields: Any) -> StrategyPlan:
    plan = {
        "channel_counts": {},
        "candidate_ids": [],
        "dropped": [],
        "judged": 0,
        "skipped_existing": 0,
        "failed": 0,
    }
    return StrategyPlan(**{**plan, **fields})


def make_ledger(**fields: Any) -> RunLedger:
    ledger = {
        "thesis_id": 1,
        "before_states": {},
        "strategies": {},
        "model": "claude-sonnet-5",
        "prompt_version_ids": {"thesis_impact": None},
        "signal_pool": {"count": 0, "fingerprint": [0, 0, 0]},
        "embeddings": {"model": "none", "texts_embedded": 0},
        "assumptions": {},
        "totals": {"planned": 0, "judged": 0, "skipped_existing": 0, "failed": 0},
        "trace_file": "unused.jsonl",
    }
    return RunLedger(**{**ledger, **fields})
