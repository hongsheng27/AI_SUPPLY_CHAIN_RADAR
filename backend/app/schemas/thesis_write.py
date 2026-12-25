"""Request and response shapes for the thesis write routes (week-10.md §2.4).

The requests forbid extra fields, so a client cannot set what only the program or
the user's confirmation sets: a thesis is created from a narrative and nothing
else, and its title, status and node come from the program.
"""

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.workspace import ThesisDetailResponse

# A narrative, not a document: all of it goes into the decomposition prompt.
NARRATIVE_MAX_LENGTH = 5000
TITLE_MAX_LENGTH = 200


class ThesisCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    raw_narrative: str = Field(min_length=20, max_length=NARRATIVE_MAX_LENGTH)


class ThesisConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # The user's edit on the confirm screen; left out, the title stays as it is.
    title: str | None = Field(default=None, min_length=1, max_length=TITLE_MAX_LENGTH)


class ThesisDecomposeResponse(BaseModel):
    thesis: ThesisDetailResponse
    # Node names from the model that match no node. Those assumptions were saved
    # without one, so their candidates come only from the companies they name
    # and from semantic similarity.
    unmatched_node_names: list[str]
