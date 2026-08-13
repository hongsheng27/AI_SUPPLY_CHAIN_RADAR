from backend.app.ai.prompts.extract_signal import (
    build_extract_signal_prompt,
    build_extract_signal_prompt_template,
)


def test_extraction_prompt_template_contains_complete_source_metadata() -> None:
    prompt = build_extract_signal_prompt_template()

    for placeholder in (
        "{{ title }}",
        "{{ source_name }}",
        "{{ source_type }}",
        "{{ url }}",
        "{{ published_at }}",
        "{{ retrieved_at }}",
        "{{ language }}",
        "{{ region }}",
    ):
        assert placeholder in prompt


def test_section_subject_reaches_the_prompt() -> None:
    """The metadata field that restores a segment's missing subject.

    A segment describing a company's business is often a separate unit from the
    heading that names it. Feeding one such body alone attributed 0 of 6 signals
    correctly; with section_subject supplied it was 6 of 6, and the source text was
    not touched -- which is what keeps the golden cases valid.
    """

    prompt = build_extract_signal_prompt(
        source_text="受惠 800G 光收發模組需求強勁",
        source_metadata={"title": "光通訊", "section_subject": "全新"},
    )

    assert "section_subject: 全新" in prompt
    assert "section_subject 只用於補上被省略的主詞" in prompt


def test_a_segment_with_no_subject_says_unknown() -> None:
    """Blank would read as a missing instruction rather than an absent value."""

    prompt = build_extract_signal_prompt(
        source_text="產業概況",
        source_metadata={"title": "報告"},
    )

    assert "section_subject: unknown" in prompt


def test_a_recorded_version_without_the_field_still_renders() -> None:
    """Replaying an older version must not require the fields added since.

    render_prompt refuses unused values, so the caller narrows what it supplies to
    what the recorded template declares.
    """

    older = "<source_text>\n{{ source_text }}\n</source_text>\n"

    rendered = build_extract_signal_prompt(
        source_text="x",
        source_metadata={"title": "t", "section_subject": "全新"},
        template=older,
    )

    assert rendered.strip() == "<source_text>\nx\n</source_text>"
