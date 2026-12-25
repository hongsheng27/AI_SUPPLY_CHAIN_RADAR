"""Request and response shapes for POST /theses/{id}/map-evidence (week-10.md §2.5).

One route serves every step of a run: without run_id it opens a run, with one
it does the run's next piece of work. The page calls it again until the phase
is done, as the batch source operations do.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.source_detail import RunStatus
from backend.app.schemas.thesis import AssumptionEvidenceState

# A judging step's pairs, at about four seconds each and eight at a time
# (收尾 3): twenty-four keeps one request near fifteen seconds, three rounds.
DEFAULT_MAX_PAIRS = 24
MAX_PAIRS_LIMIT = 50


class MapEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: int | None = Field(default=None, gt=0)
    max_pairs: int = Field(default=DEFAULT_MAX_PAIRS, ge=1, le=MAX_PAIRS_LIMIT)


class ChangedAssumption(BaseModel):
    """One assumption whose evidence state a run changed (§2.6)."""

    assumption_id: int
    description: str
    before: AssumptionEvidenceState
    after: AssumptionEvidenceState


class AgentProgress(BaseModel):
    """Where round two of a run with the agent phase stands (§2.6 階段三)."""

    # False until round one is judged and the agents are planned.
    planned: bool
    # Agents that have run in this run, and agents still queued.
    ran: int
    queued: int


class MapEvidenceResponse(BaseModel):
    run_id: int
    # What the next call will do; "done" once the run is closed.
    phase: Literal["judging", "agent", "done"]
    # Pairs judged so far in this run, out of total; failed pairs count in both.
    done: int
    total: int
    failed: int
    # Assumptions whose state the run changed, once it is closed; empty if none.
    changed_assumptions: list[ChangedAssumption] | None = None
    # None when the run has no agent phase (THESIS_AGENT was off when it opened).
    agent: AgentProgress | None = None


# --- reading runs back (week-10.md §2.6, §2.7 item 3) -----------------------------


class RunTotals(BaseModel):
    # Pairs the run set out to judge; pairs judged before it are not among them.
    planned: int
    judged: int
    skipped_existing: int
    failed: int


class MappingRunSummary(BaseModel):
    """One mapping run of a thesis, as GET /theses/{id}/runs lists it."""

    id: int
    status: RunStatus
    started_at: datetime | None = None
    ended_at: datetime | None = None
    # Why the run was closed as failed.
    error_message: str | None = None
    model: str
    # Each strategy's parameters, such as retrieval_v1's semantic_top_k and cap.
    strategies: dict[str, dict[str, int]]
    prompt_version_ids: dict[str, int | None]
    totals: RunTotals
    # Assumptions whose state the run changed; None until it closes as a success.
    changed_count: int | None = None


class MappingRunListResponse(BaseModel):
    items: list[MappingRunSummary]
    total: int


class StrategyScan(BaseModel):
    """What one strategy looked at for one assumption in a run."""

    strategy: str
    # Hits per channel, before the channels are joined and capped.
    channel_counts: dict[str, int]
    # After the cap, and the ones the cap cut.
    candidates: int
    dropped: int
    judged: int
    skipped_existing: int
    failed: int


class EvidenceGap(BaseModel):
    """Why an assumption has no directional evidence: how the latest run that
    closed as a success looked for it (§2.6 "缺口說明").
    """

    run_id: int
    ended_at: datetime | None = None
    scans: list[StrategyScan]
