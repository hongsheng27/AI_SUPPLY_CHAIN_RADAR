"""Turn a model's proposed anchors into stored segments, or refuse.

The model decides where a document divides and who each part is about. This
resolves those decisions against raw_text and rejects the whole document if they
do not hold together, because a partly-resolved segmentation is worse than none:
extraction would silently skip whatever fell outside it.
"""

import re
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.app.ai.prompts.rendering import render_prompt
from backend.app.ai.prompts.segment_document import (
    SEGMENT_DOCUMENT_PROMPT_TEMPLATE,
    SEGMENT_DOCUMENT_TOOL_NAME,
    build_segment_document_tool,
)
from backend.app.ai.providers.base import LLMProvider, ProviderUnavailableError
from backend.app.ai.providers.mock_provider import MockProvider
from backend.app.models.document_segment import DocumentSegment
from backend.app.models.prompt_version import PromptVersion
from backend.app.models.source_document import SourceDocument
from backend.app.services.graph.entity_resolution import CompanyResolver

DEFAULT_SEGMENTATION_VERSION = "v2"
MOCK_SEGMENTATION_VERSION = "mock"


class SegmentationError(RuntimeError):
    """The proposed segmentation cannot be used."""


def default_segmentation_version(provider: LLMProvider) -> str:
    """The version a provider's segments are kept under.

    The mock puts a whole document in one segment. Under the real version, a real
    model would later find that document already segmented and read it in one call.
    """

    if isinstance(provider, MockProvider):
        return MOCK_SEGMENTATION_VERSION

    return DEFAULT_SEGMENTATION_VERSION


@dataclass(frozen=True)
class ResolvedSegment:
    segment_index: int
    anchor: str
    start_offset: int
    end_offset: int
    subject: str | None

    def text(self, raw_text: str) -> str:
        return raw_text[self.start_offset : self.end_offset]


def text_field(entry: object, name: str) -> str | None:
    """A text the model was asked for, or None when it sent anything else."""

    value = entry.get(name) if isinstance(entry, dict) else None

    if not isinstance(value, str):
        return None

    return value.strip() or None


def find_anchor(raw_text: str, anchor: str, start: int = 0) -> re.Match[str] | None:
    """Find the anchor by its words, whatever lies between them.

    The model copies the words reliably, but not always what is around them: it may
    write a line break as a space, or a heading's # as ##. The words alone say where
    the unit begins. Marks before them on the same line, like that #, belong to the
    unit too, as do any marks and blank lines at the top of the document.
    """

    words = re.findall(r"\w+", anchor)

    if not words:
        return None

    marks_before = r"(\A\W*|^[^\w\n]*)?"
    pattern = marks_before + r"\W+".join(words)

    return re.compile(pattern, re.MULTILINE).search(raw_text, start)


def resolve_segments(raw_text: str, entries: list[dict]) -> list[ResolvedSegment]:
    """Locate each anchor and turn the sequence into spans.

    Refuses rather than repairs, on three conditions:

        an anchor whose words are not in raw_text -- the model paraphrased, so
        nobody knows where the unit was meant to begin
        anchors out of order -- spans would overlap or run backwards
        a first anchor past the start -- the text before it would belong to no
        segment and would never be read

    Each anchor is searched from the end of the previous one, so a heading repeated
    later in a document resolves to its own occurrence rather than the first.
    """

    if not entries:
        raise SegmentationError("The model returned no segments.")

    resolved: list[ResolvedSegment] = []
    searched_from = 0

    for index, entry in enumerate(entries):
        anchor = text_field(entry, "anchor")

        if anchor is None:
            raise SegmentationError(f"Segment {index} has no anchor.")

        found = find_anchor(raw_text, anchor, searched_from)

        if found is None:
            # Searching forward means an out-of-order anchor also comes back
            # missing. Look again from the start to say which of the two it is,
            # since they call for different fixes.
            earlier = find_anchor(raw_text, anchor)

            if earlier is not None:
                raise SegmentationError(
                    f"Segment {index} anchor {anchor!r} occurs at offset "
                    f"{earlier.start()}, before segment {index - 1} at offset "
                    f"{searched_from}. The segments came back out of document "
                    "order, so spans would run backwards."
                )

            raise SegmentationError(
                f"Segment {index} anchor {anchor!r} is not in the document. The "
                "model rewrote it rather than quoting, so where the unit begins is "
                "unknown."
            )

        resolved.append(
            ResolvedSegment(
                segment_index=index,
                # The document's own characters, which later reads check against.
                anchor=found.group(),
                start_offset=found.start(),
                # Filled in below, once the next start is known.
                end_offset=found.start(),
                subject=text_field(entry, "subject"),
            )
        )
        searched_from = found.end()

    if resolved[0].start_offset != 0:
        raise SegmentationError(
            f"The first segment starts at {resolved[0].start_offset}, so the "
            f"{resolved[0].start_offset} characters before it belong to no segment "
            "and would never be extracted from."
        )

    starts = [segment.start_offset for segment in resolved] + [len(raw_text)]

    return [
        ResolvedSegment(
            segment_index=segment.segment_index,
            anchor=segment.anchor,
            start_offset=segment.start_offset,
            end_offset=starts[position + 1],
            subject=segment.subject,
        )
        for position, segment in enumerate(resolved)
    ]


def resolve_subject_company_ids(
    db: Session,
    subjects: list[str | None],
) -> dict[str, int]:
    """Map the subjects the model wrote onto companies the graph holds.

    Uses the shared resolver, so the subject of a segment and the company of a
    signal are decided by the same rules. The local containment match this replaced
    could not reach 美光 from Micron, which was 47 of the 81 unresolved subjects, and
    it would have matched on substrings -- a wrong company reads as fact where an
    unresolved one is visibly unattributed.
    """

    resolver = CompanyResolver(db)
    resolved: dict[str, int] = {}

    for subject in subjects:
        if not subject or subject in resolved:
            continue

        company = resolver.resolve(subject)

        if company is not None:
            resolved[subject] = company.id

    return resolved


def propose_segments(
    source: SourceDocument, provider: LLMProvider
) -> list[ResolvedSegment]:
    """Ask the model where the document divides, and resolve its answer."""

    raw_text = source.raw_text or ""

    try:
        answer = provider.generate_tool_input(
            prompt=render_prompt(
                SEGMENT_DOCUMENT_PROMPT_TEMPLATE,
                {"title": source.title or "", "text": raw_text},
            ),
            tool=build_segment_document_tool(),
            tool_name=SEGMENT_DOCUMENT_TOOL_NAME,
        )
    except ProviderUnavailableError:
        raise
    except RuntimeError as error:
        # The model answered, but was cut off or did not use the tool.
        raise SegmentationError(f"No usable segmentation: {error}") from error

    return resolve_segments(raw_text, answer.get("segments") or [])


def segment_source_document(
    *,
    db: Session,
    source: SourceDocument,
    provider: LLMProvider,
    segmentation_version: str = DEFAULT_SEGMENTATION_VERSION,
    replace: bool = False,
) -> list[DocumentSegment]:
    if not (source.raw_text or "").strip():
        raise SegmentationError(f"Document {source.id} has no text to segment.")

    existing = db.scalar(
        select(func.count(DocumentSegment.id)).where(
            DocumentSegment.segmentation_version == segmentation_version,
            DocumentSegment.source_document_id == source.id,
        )
    )

    if existing and not replace:
        raise SegmentationError(
            f"Document {source.id} is already segmented under "
            f"{segmentation_version!r}. Pass replace to redo it, or open a new "
            "version -- overwriting silently would move ground that golden cases "
            "and reported figures stand on."
        )

    prompt_version = db.scalar(
        select(PromptVersion)
        .where(
            PromptVersion.task_type == "document_segmentation",
            PromptVersion.prompt_text == SEGMENT_DOCUMENT_PROMPT_TEMPLATE,
        )
        .order_by(PromptVersion.id.desc())
    )

    if prompt_version is None:
        raise SegmentationError(
            "The segmentation template is not recorded in prompt_versions, so these "
            "segments could not say which prompt produced them. Record it: "
            "python -m backend.scripts.register_prompt_version --all"
        )

    try:
        resolved = propose_segments(source, provider)
    except SegmentationError:
        # Asked once more, because one bad anchor is enough to refuse an answer and
        # the next answer rarely has one. A second refusal reaches the caller.
        resolved = propose_segments(source, provider)

    company_ids = resolve_subject_company_ids(
        db, [segment.subject for segment in resolved]
    )

    if existing:
        db.execute(
            delete(DocumentSegment).where(
                DocumentSegment.segmentation_version == segmentation_version,
                DocumentSegment.source_document_id == source.id,
            )
        )

    segments = [
        DocumentSegment(
            segmentation_version=segmentation_version,
            source_document_id=source.id,
            segment_index=segment.segment_index,
            anchor=segment.anchor,
            start_offset=segment.start_offset,
            end_offset=segment.end_offset,
            subject=segment.subject,
            subject_company_id=(
                company_ids.get(segment.subject) if segment.subject else None
            ),
            prompt_version_id=prompt_version.id,
            model_name=getattr(provider, "model", None),
        )
        for segment in resolved
    ]
    db.add_all(segments)
    db.commit()

    return segments


def read_segment_text(raw_text: str, segment: DocumentSegment) -> str:
    """The segment's text, with the anchor re-checked.

    The same guard the golden cases use: an edit to raw_text shifts every later
    offset, and a silently shifted segment measures the model against text nobody
    chose.
    """

    text = raw_text[segment.start_offset : segment.end_offset]

    if not text.startswith(segment.anchor):
        raise SegmentationError(
            f"Segment {segment.id} no longer starts with its anchor "
            f"{segment.anchor!r}. The document changed under the segmentation; "
            "re-segment as a new version rather than trusting these offsets."
        )

    return text
