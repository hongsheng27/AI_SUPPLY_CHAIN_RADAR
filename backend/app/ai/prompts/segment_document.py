"""The prompt that decides where a document divides and who each part is about.

Asks for anchors, not text. Grounding checks cited evidence against raw_text by
exact substring, so a paraphrased or re-punctuated anchor would cut the document at
the wrong place, or not resolve at all. The model quotes; the cutting happens
locally.

A text rule was written first and rejected. Matching headings shaped like
"10. 全新（2455）" works on this corpus's transcripts and nothing else, fails
silently when a new source is laid out differently, and mis-attributed a company
the graph does not hold. The corpus grows with sources whose format nobody
controls, so the decision cannot rest on a format.
"""

SEGMENT_DOCUMENT_TOOL_NAME = "record_document_segments"

# Recorded under this label. A changed text needs a new one (test_prompt_labels).
SEGMENT_DOCUMENT_PROMPT_VERSION = "v2-en"
SEGMENT_DOCUMENT_PROMPT_TEMPLATE = """You are dividing an industry research \
document into the units an extraction pipeline will read one at a time.

Return one entry per unit, in the order they appear in the document.

For each unit:
- anchor: the first 8 to 15 words of the unit, copied EXACTLY from the document. \
In text that has no spaces between words, the first 12 to 30 characters. Copy the \
characters as they are, including punctuation, spacing and line breaks. Do not \
translate, correct, summarise or re-punctuate. If the anchor is not a verbatim \
substring of the document the entry is unusable.
- subject: the company this unit is about, written as the document writes it, or \
null if the unit is not about one identifiable company.

How to choose the units:
- A unit should be self-contained enough that someone reading only it can tell \
what it says and who it is about.
- Keep a heading together with the text that belongs to it. A heading naming a \
company, followed by that company's business description, is ONE unit.
- Keep a table together with its header row.
- Split where the topic or the company changes.
- The first unit must start at the very beginning of the document.
- Do not skip any part of the document. Consecutive anchors define the boundaries, \
so anything between two anchors belongs to the earlier unit.

Document title: {{title}}

Document:
{{text}}
"""


def build_segment_document_tool() -> dict:
    return {
        "name": SEGMENT_DOCUMENT_TOOL_NAME,
        "description": "Record the units of a document and who each is about.",
        "input_schema": {
            "type": "object",
            "properties": {
                "segments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "anchor": {
                                "type": "string",
                                "description": (
                                    "The first words of the unit, copied exactly "
                                    "from the document."
                                ),
                            },
                            "subject": {
                                "type": ["string", "null"],
                                "description": (
                                    "The company this unit is about, as written "
                                    "in the document, or null."
                                ),
                            },
                        },
                        "required": ["anchor", "subject"],
                    },
                }
            },
            "required": ["segments"],
        },
    }
