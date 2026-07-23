from pydantic import BaseModel, Field


class PromptVersionCreate(BaseModel):
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)
    task_type: str = Field(min_length=1)
    prompt_text: str = Field(min_length=1)
    model_provider: str | None = None
    model_name: str | None = None
