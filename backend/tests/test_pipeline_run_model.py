"""The PipelineRun ledger table: the model, and the migration that creates it.

The migration runs here on SQLite, so the table the tests use is the one the
migration builds, and a column the model and the migration disagree on fails.
"""

import importlib.util
from collections.abc import Callable, Generator
from pathlib import Path
from types import ModuleType

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.models import PipelineRun
from backend.app.schemas.source_detail import RunStatus

MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "1855f5b9769a_add_pipeline_runs.py"
)

# The shape week-10.md §2.9 sketches, cut down: JSON object keys are strings.
LEDGER = {
    "thesis_id": 3,
    "before_states": {"11": "missing_evidence"},
    "strategies": {"retrieval_v1": {"semantic_top_k": 30, "cap": 80}},
    "assumptions": {
        "11": {"retrieval_v1": {"candidate_ids": [4, 9], "judged": 2, "failed": 0}}
    },
}


def load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("add_pipeline_runs", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_step(engine: Engine, step: Callable[[], None]) -> None:
    # Operations.context points alembic's op at this connection, as alembic
    # does when it runs a migration.
    with (
        engine.begin() as connection,
        Operations.context(MigrationContext.configure(connection)),
    ):
        step()


@pytest.fixture
def engine() -> Generator[Engine, None, None]:
    engine = sa.create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    run_step(engine, load_migration().upgrade)
    yield engine
    engine.dispose()


@pytest.fixture
def make_session(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_the_migration_builds_the_table_the_model_describes(engine: Engine) -> None:
    dialect = engine.dialect
    built = {
        column["name"]: column
        for column in sa.inspect(engine).get_columns("pipeline_runs")
    }
    model = PipelineRun.__table__.columns

    assert set(built) == {column.name for column in model}

    for column in model:
        reflected = built[column.name]
        assert str(reflected["type"]) == str(column.type.compile(dialect=dialect))
        assert reflected["nullable"] == column.nullable, column.name
        assert (reflected["default"] is not None) == (
            column.server_default is not None
        ), column.name


def test_the_metadata_attribute_is_stored_in_a_column_named_metadata(
    engine: Engine,
    make_session: sessionmaker[Session],
) -> None:
    with make_session() as db:
        db.add(
            PipelineRun(
                run_type="thesis_evidence_mapping",
                status=RunStatus.RUNNING,
                run_metadata={"thesis_id": 3},
            )
        )
        db.commit()

    with engine.connect() as connection:
        stored = connection.execute(
            sa.text("SELECT metadata FROM pipeline_runs")
        ).scalar_one()

    assert stored == '{"thesis_id": 3}'


def test_a_run_keeps_its_nested_ledger_and_gets_its_times(
    make_session: sessionmaker[Session],
) -> None:
    with make_session() as db:
        run = PipelineRun(
            run_type="thesis_evidence_mapping",
            status=RunStatus.RUNNING,
            run_metadata=LEDGER,
        )
        db.add(run)
        db.commit()
        run_id = run.id

    with make_session() as db:
        saved = db.get(PipelineRun, run_id)

        assert saved is not None
        assert saved.run_metadata == LEDGER
        assert saved.status == "running"
        assert saved.created_at is not None
        assert saved.updated_at is not None
        assert saved.started_at is None
        assert saved.ended_at is None
        assert saved.error_message is None


def test_a_change_inside_the_ledger_is_saved_only_by_assigning_a_new_dict(
    make_session: sessionmaker[Session],
) -> None:
    with make_session() as db:
        run = PipelineRun(
            run_type="thesis_evidence_mapping",
            status=RunStatus.RUNNING,
            run_metadata={"thesis_id": 3, "totals": {"judged": 0}},
        )
        db.add(run)
        db.commit()
        run_id = run.id

    with make_session() as db:
        run = db.get(PipelineRun, run_id)
        assert run is not None
        assert run.run_metadata is not None
        run.run_metadata["totals"]["judged"] = 5
        db.commit()

    with make_session() as db:
        run = db.get(PipelineRun, run_id)
        assert run is not None
        assert run.run_metadata == {"thesis_id": 3, "totals": {"judged": 0}}

        run.run_metadata = {**run.run_metadata, "totals": {"judged": 5}}
        db.commit()

    with make_session() as db:
        run = db.get(PipelineRun, run_id)
        assert run is not None
        assert run.run_metadata == {"thesis_id": 3, "totals": {"judged": 5}}


def test_a_thesis_runs_are_found_by_the_thesis_id_in_the_ledger(
    make_session: sessionmaker[Session],
) -> None:
    with make_session() as db:
        db.add_all(
            PipelineRun(
                run_type="thesis_evidence_mapping",
                status=RunStatus.SUCCESS,
                run_metadata={"thesis_id": thesis_id},
            )
            for thesis_id in (3, 4, 3)
        )
        db.commit()

        found = db.scalars(
            sa.select(PipelineRun).where(
                PipelineRun.run_metadata["thesis_id"].as_integer() == 3
            )
        ).all()

    assert len(found) == 2


def test_the_downgrade_drops_the_table(engine: Engine) -> None:
    run_step(engine, load_migration().downgrade)

    assert "pipeline_runs" not in sa.inspect(engine).get_table_names()
