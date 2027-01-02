from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class LabelUpdate(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)] = (
        Field(description="Key or name of a topic or label; anything else makes a new label")
    )
    applies: bool | None = Field(description="true: applies, false: wrong topic, null: clear")


class ArticleLabel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    applies: bool
    labelled_at: datetime


class LabelChoice(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    is_topic: bool
