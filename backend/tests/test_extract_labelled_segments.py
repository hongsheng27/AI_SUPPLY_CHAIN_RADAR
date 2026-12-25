import json

import pytest

from backend.scripts.extract_labelled_segments import (
    HOLDOUT_SEGMENTS_V2,
    labelled_segments,
    load_recorded,
)
from backend.scripts.score_holdout import holdout_segments


def test_recorded_output_reads_back_as_document_and_segment_entry(tmp_path):
    entry = {"segment_index": 4, "grounded": [], "rejected_count": 1}
    path = tmp_path / "run.json"
    path.write_text(
        json.dumps({"runs": [{"source_document_id": 8, "segments": [entry]}]}),
        encoding="utf-8",
    )

    assert load_recorded(path) == [(8, entry)]


def test_the_held_out_set_is_twenty_one_distinct_segments():
    assert len(set(HOLDOUT_SEGMENTS_V2)) == 21


def test_v2_scoring_uses_the_recorded_positions_without_a_draw():
    assert holdout_segments(None, "v2") == sorted(HOLDOUT_SEGMENTS_V2)


def test_other_segmentations_are_refused():
    with pytest.raises(SystemExit, match="recorded for v2"):
        labelled_segments(None, "v1")
