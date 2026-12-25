"""A mapping run's ledger: what it planned, what came of it, and under what settings.

One run is worked through over many requests (evidence_mapping_service), so
whatever a later request needs is kept on the run itself, as JSON in
PipelineRun.run_metadata. RunLedger, at the end of the models, is that JSON:

    assumptions      the plan: for each assumption, the signals each strategy
                     proposed, and how many of those pairs are judged
    totals           the plans' counts, added up
    before_states    each assumption's evidence state when the run opened
    after_states     and when it closed
    agent            round two, in a run that has one: which agents to run
    everything else  what the run works under, such as the thesis, the model,
                     the prompts and each strategy's settings

Only this module touches the column. To change a ledger, read it, change the
model and write it back.

A run is a record, so an old ledger has to keep loading. A field with a default
came after the first runs and may be missing: it stays missing when the ledger
is written back. A key these models do not know is kept as it is.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement

from backend.app.models import PipelineRun

# The strategy name an agent's settings and plans are kept under.
AGENT_STRATEGY = "agent_v1"


class LedgerPart(BaseModel):
    """What every part shares: a key it does not know is kept, not dropped."""

    model_config = ConfigDict(extra="allow")


class SignalPoolRecord(LedgerPart):
    """The signals the run planned against, in numbers that tell a later run
    whether they have changed."""

    count: int
    # SignalPool.fingerprint: count, highest id, total summary length.
    fingerprint: list[int]


class EmbeddingRecord(LedgerPart):
    """What planning sent to the embedding service, which takes time and money."""

    model: str
    # Signal summaries sent; one with a stored vector is not sent again.
    texts_embedded: int


class StrategyPlan(LedgerPart):
    """The signals one strategy proposed for one assumption, and how many of
    those pairs are judged so far."""

    # Signals each channel found, before the channels are joined and capped.
    channel_counts: dict[str, int]
    # Signal ids in rank order, the order they are judged in.
    candidate_ids: list[int]
    # Cut by the cap, so a signal the cap lost is not taken for one the search
    # never found.
    dropped: list[int]
    judged: int
    # Judged before this run, so the run does not owe them.
    skipped_existing: int
    failed: int
    # Left for the next run (pending_pairs). Missing until a pair fails.
    failed_ids: list[int] = []


class LookKey(LedgerPart):
    """Everything an agent's look into an assumption depended on. When a later
    run would look under an equal key, it does not look again (agent_stage)."""

    # The fingerprints of the signals and of the chunks it could search.
    signal_pool: list[int]
    chunks: list[int]
    prompt_version_id: int | None
    model: str
    budget: dict[str, int]
    mode: str
    look_for: str
    # A digest of the assumption's text.
    assumption: str


class RejectedNomination(LedgerPart):
    """A signal an agent nominated that failed a check, and which check."""

    signal_id: int
    reason: str


class AgentPlan(StrategyPlan):
    """One agent's plan. candidate_ids are the nominations that passed the
    checks; the fields added here record how it searched, for people to read
    and for a later run to compare. The judge never sees them."""

    mode: str
    look_for: str
    # submitted, or why it ended without submitting (agent_runtime).
    stop_reason: str
    # Set only when that is what stopped it: the limit it reached, or the
    # provider's error.
    exhausted: str | None
    error: str | None
    turns: int
    tool_calls: int
    tool_errors: int
    usage: dict[str, int]
    # What it submitted; None or empty when it stopped without submitting.
    outcome: str | None
    nominated_ids: list[int]
    rejected: list[RejectedNomination]
    # Its reason for each nomination, by signal id.
    whys: dict[int, str]
    # Chunk ids of passages that matter but have no signal to nominate.
    passages_without_signal: list[int]
    # Its own account of what it searched.
    searched: str
    looked_with: LookKey


# An agent's plan has a first-round plan's fields too, so it is tried first. A
# first-round plan has none of the agent's, so it is never read as one.
Plan = Annotated[AgentPlan | StrategyPlan, Field(union_mode="left_to_right")]


class LedgerTotals(LedgerPart):
    """The plans' counts added up: the progress the page shows."""

    # Pairs the run set out to judge, so not those judged before it.
    planned: int
    judged: int
    skipped_existing: int
    failed: int


class QueuedAgent(LedgerPart):
    """An agent still to run: for which assumption, and what it looks for."""

    assumption_id: int
    # fill_gap or seek_counter (agent_stage.agent_assignment).
    mode: str
    # either, support or weaken.
    look_for: str


class AgentPhase(LedgerPart):
    """Round two, which only a run opened with THESIS_AGENT=on has: which modes
    its agents may use, and which agents are still to run."""

    modes: list[str]
    # corpus_fingerprint when the run opened: chunk count, highest id, total
    # text length.
    chunk_fingerprint: list[int]
    # None until round one is judged and plan_agents fills both in.
    round_one_states: dict[int, str] | None
    queue: list[QueuedAgent] | None
    # Why each assumption without an agent has none, by assumption id.
    skipped: dict[int, str]


class RunLedger(LedgerPart):
    """The whole ledger. The fields are in the order a run fills them in."""

    thesis_id: int
    # Each assumption's evidence state when the run opened, by assumption id;
    # after_states has them again once it closes.
    before_states: dict[int, str]
    # Each strategy's settings, by strategy name.
    strategies: dict[str, dict[str, int]]
    # One model, one reasoning setting and one version of each prompt for the
    # whole run, so the ledger can say what made every judgment in it.
    model: str
    thinking_budget: int | None = None
    # By the prompt's task type; None while that prompt is not registered.
    prompt_version_ids: dict[str, int | None]
    signal_pool: SignalPoolRecord
    embeddings: EmbeddingRecord
    # Each assumption's plans: by assumption id, then by strategy name.
    assumptions: dict[int, dict[str, Plan]]
    totals: LedgerTotals
    trace_file: str
    agent: AgentPhase | None = None
    after_states: dict[int, str] | None = None

    def record_outcome(
        self,
        *,
        assumption_id: int,
        strategy: str,
        signal_id: int,
        outcome: Literal["judged", "failed"],
    ) -> None:
        """Count one pair, in its plan and in the totals, so the two agree."""

        plan = self.assumptions[assumption_id][strategy]

        if outcome == "judged":
            plan.judged += 1
            self.totals.judged += 1
        else:
            plan.failed += 1
            self.totals.failed += 1
            # A new list, not an append: write_ledger only writes a field that
            # was read or assigned, and this one starts out as its default.
            plan.failed_ids = [*plan.failed_ids, signal_id]


def read_ledger(run: PipelineRun) -> RunLedger:
    """The run's ledger as a model of its own: a change to it is not saved
    until write_ledger."""

    return RunLedger.model_validate(run.run_metadata)


def write_ledger(run: PipelineRun, ledger: RunLedger) -> None:
    """Put a ledger back on its run; the caller commits.

    SQLAlchemy does not notice a change made inside a JSON value, only a new
    value, so a new one is assigned. Fields that were never set are left out
    (exclude_unset), which keeps a missing key missing.
    """

    run.run_metadata = ledger.model_dump(mode="json", exclude_unset=True)


def is_for_thesis(thesis_id: int) -> ColumnElement[bool]:
    """For a query on runs: whether the ledger names this thesis. The database
    looks inside the JSON, so no other thesis's run is loaded."""

    return PipelineRun.run_metadata["thesis_id"].as_integer() == thesis_id
