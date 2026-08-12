"""Render a stored prompt template into a concrete prompt.

Why this module exists: during the Week 9.5 spike the prompt was built by a
hardcoded function, so `PromptVersion` was only a *record* of what a prompt had
once been, not something that could be run again. The moment the template
changed, the earlier baseline became unreproducible -- recovering it meant
checking out old code, and the first attempt at doing that produced a
mislabeled evaluation run. See docs/learning/week-09-7.md §3.1.

With rendering separated from authoring, `PromptVersion.prompt_text` is an
executable artifact: any recorded version can be rerun without touching code.
"""

import re

# Deliberately narrow: lowercase names with underscores. A typo like
# {{ SourceText }} then fails loudly as an unknown placeholder rather than
# silently surviving into the prompt sent to the model.
PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")


def find_placeholders(template: str) -> set[str]:
    return set(PLACEHOLDER_PATTERN.findall(template))


def render_prompt(template: str, values: dict[str, str]) -> str:
    """Substitute every placeholder, refusing partial or unused substitutions.

    Both directions are errors. A missing value would send `{{ source_text }}`
    to the model verbatim; an unused value usually means the caller thinks it is
    filling a field the template does not have, which silently drops context.
    """

    placeholders = find_placeholders(template)
    provided = set(values)

    missing = placeholders - provided
    if missing:
        raise ValueError(
            f"Prompt template needs values for {sorted(missing)}, "
            f"but only {sorted(provided)} were provided."
        )

    unused = provided - placeholders
    if unused:
        raise ValueError(
            f"Values {sorted(unused)} were provided but the template has no "
            f"such placeholders; it declares {sorted(placeholders)}."
        )

    return PLACEHOLDER_PATTERN.sub(
        lambda match: values[match.group(1)],
        template,
    )
