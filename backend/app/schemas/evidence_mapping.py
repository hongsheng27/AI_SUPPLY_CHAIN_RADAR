"""Request and response shapes for POST /theses/{id}/map-evidence (week-10.md §2.5).

One route serves every step of a run: without run_id it opens a run, with one
it does the run's next piece of work. The page calls it again until the phase
is done, as the batch source operations do.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# A judging step's pairs, at about four seconds each: ten keeps one request near
# forty seconds.
DEFAULT_MAX_PAIRS = 10
MAX_PAIRS_LIMIT = 50


class MapEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: int | None = Field(default=None, gt=0)
    max_pairs: int = Field(default=DEFAULT_MAX_PAIRS, ge=1, le=MAX_PAIRS_LIMIT)


class MapEvidenceResponse(BaseModel):
    run_id: int
    # What the next call will do; "done" once the run is closed.
    phase: Literal["judging", "agent", "done"]
    # Pairs judged so far in this run, out of total; failed pairs count in both.
    done: int
    total: int
    failed: int
    # Assumption ids whose state changed, once the run is closed.
    changed_assumptions: list[int] | None = None
