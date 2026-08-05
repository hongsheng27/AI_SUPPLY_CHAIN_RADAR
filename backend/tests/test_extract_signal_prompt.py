from backend.app.ai.prompts.extract_signal import (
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
