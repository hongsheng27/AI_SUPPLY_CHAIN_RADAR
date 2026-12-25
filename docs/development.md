# Development Workflow

This document records project-level engineering conventions. Keep it practical and update it when the workflow changes.

## Commit Message Convention

Use:

```text
<type>(<scope>): <summary>

<body>
```

### Types

```text
feat      New product or engineering capability
fix       Bug fix
docs      Documentation-only change
refactor  Internal restructure without behavior change
test      Tests or test fixtures
chore     Tooling, config, dependency, or maintenance work
data      Source data, fixtures, seed data, or metadata
```

### Scopes

Prefer module-level scopes:

```text
backend
extraction
schemas
providers
docs
data
rag
evaluation
frontend
```

### Summary Rules

- Use English.
- Use imperative style.
- Keep it under 72 characters when reasonable.
- Do not end with a period.

Examples:

```text
feat(extraction): add structured signal extraction pipeline
fix(extraction): validate evidence text against source excerpt
docs(pipeline): document citation grounding flow
data(sources): add TSMC annual report excerpt fixture
refactor(providers): move LLM selection into provider factory
```

## Commit Body

Use a commit body when the commit includes meaningful implementation work,
multiple files, or a learning milestone.

The body should:

- Use bullet points.
- Start each bullet with an imperative verb, such as `Add`, `Update`, `Document`, `Validate`, `Refactor`, or `Ignore`.
- Describe concrete changes, not vague outcomes.
- Mention the main technical artifact or behavior changed.
- Keep each bullet focused on one action.
- Avoid duplicating the subject line.
- Avoid generic bullets like `Update files`, `Fix stuff`, or `Make improvements`.
- Include verification or documentation work when it is part of the commit.

Example:

```text
feat(backend): add structured signal extraction pipeline

- Add ExtractedSignal Pydantic schema and enum validation
- Add Claude tool-use prompt, provider interface, and provider factory
- Add mock provider for local extraction validation
- Add TSMC 2025 source excerpt and metadata fixture
- Add CLI script for source-based extraction with evidence grounding
- Add AI pipeline and data source documentation
```

Good example:

```text
feat(persistence): add week 2 database persistence slice

- Add SQLAlchemy database setup with SQLite-backed local storage
- Add SourceDocument and ExtractedSignal ORM models with foreign key linkage
- Add table creation script for local persistence setup
- Add SourceDocument-only insert script for database session practice
- Add end-to-end persistence script for mock and Claude extraction outputs
- Document Week 2 learning notes, run commands, and SQLite join validation
- Ignore local SQLite database artifacts
```

Weak example:

```text
feat(persistence): add week 2 database persistence slice

- Add database stuff
- Update docs
- Fix scripts
```

The body should let a future reader understand what actually changed without
opening the diff first.

## AI-Assisted Commit Flow

When asking an AI agent to commit:

```text
1. Run git status first.
2. Identify unrelated dirty changes.
3. Stage only files relevant to the current task.
4. Do not stage unrelated deletions or user changes.
5. Show the proposed commit message before amending or committing, unless the user already approved it.
6. Prefer non-interactive git commands.
7. After commit, report the commit hash and remaining unstaged changes.
```

## Learning Workflow

For learn-by-building tasks:

```text
Important core logic:
User should type or review closely.

Boilerplate:
AI may implement directly after explaining purpose.
```

Examples of core logic:

```text
Pydantic schemas
LLM prompts and tool schemas
Validation flow
Citation grounding
RAG retrieval logic
Evaluation logic
```

Examples of boilerplate:

```text
__init__.py files
Folder structure
Requirements files
Basic CLI argument parsing
Simple docs updates
CRUD scaffolding
```

## Graph Maintenance

To seed or synchronize the human-maintained canonical supply-chain graph:

```bash
.venv/bin/python -m backend.scripts.seed_supply_chain_graph
```

This is the only graph-seed entrypoint. It synchronizes the reviewed companies,
nodes, exposures, and node relations without reading `ExtractedSignal` or
requiring local corpus text. Re-running it is idempotent. Week 9 representative
sources and the deferred database-evidence decision are recorded in
`docs/week-09-graph-evidence-notes.md`.

Canonical graph changes do not automatically rewrite foreign keys on previously
persisted `ExtractedSignal` rows. After adding or correcting reviewed companies
or nodes, preview the deterministic reconciliation:

```bash
.venv/bin/python -m backend.scripts.backfill_signal_graph_mapping
```

The default is a read-only dry run. It inspects only the latest successful run
per `SourceDocument` for `ClaudeProvider`, fills only currently null
`company_id` / `node_id` values by unambiguous exact `name`, `name_en`, ticker,
or node-name matches, and reports what would remain unresolved. It does not call
Claude or Voyage and does not alter the persisted AI text fields.

After reviewing the counts, apply the same deterministic changes explicitly:

```bash
.venv/bin/python -m backend.scripts.backfill_signal_graph_mapping --apply
```

Use `--provider <ProviderClassName>` when reconciling another production
provider. This is an event-triggered maintenance command for canonical graph or
resolver changes, legacy imports, and approved alias migrations. Do not run it
automatically after every upload, and do not use it as a fuzzy-matching shortcut.
Repeated `--apply` runs are idempotent.

After reconciliation, regenerate the read-only unmapped-entity audit:

```bash
.venv/bin/python -m backend.scripts.report_unmapped_graph_entities
```

The current operational report is written to
`outputs/graph/unmapped-entities.md`. It contains local corpus evidence previews,
is intentionally git-ignored, and may be overwritten after each canonical graph
or resolver change. Use `--output <path>` for a separate provider-specific or
historical snapshot. One-time human review artifacts belong under
`outputs/reviews/<iteration>/`, not in tracked product documentation.

```bash
.venv/bin/python -m backend.scripts.query_company_graph_context TSMC
```
