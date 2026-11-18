from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

TaskType = Literal["bug", "feature", "chore"]
Status = Literal["planned", "in_progress", "done"]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Description = Annotated[str, StringConstraints(max_length=2000)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TaskCreate(Input):
    title: Title
    description: Description = ""
    type: TaskType


class TaskCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    type: TaskType
    status: Status
    author_id: int
    created_at: datetime


class TaskRead(TaskCard):
    description: str
