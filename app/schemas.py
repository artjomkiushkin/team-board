from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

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


class TaskUpdate(Input):
    title: Title | None = None
    description: Description | None = None
    type: TaskType | None = None
    status: Status | None = None

    @model_validator(mode="after")
    def check_changes(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Укажите хотя бы одно изменение")
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"Поле {field} не может быть null")
        return self


Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]
Login = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=3,
        max_length=40,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    ),
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class Credentials(Input):
    login: Login
    password: Password


class Registration(Credentials):
    first_name: Name
    last_name: Name


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    login: str
    first_name: str
    last_name: str


class AccessToken(BaseModel):
    access_token: str


class Tokens(AccessToken):
    refresh_token: str
