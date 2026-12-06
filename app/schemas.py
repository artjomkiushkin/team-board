from datetime import date as Date
from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.constants import MAX_INT32

TaskType = Literal["bug", "feature", "chore"]
Status = Literal["planned", "in_progress", "done"]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Description = Annotated[str, StringConstraints(max_length=2000)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


def unique_ids(ids: list[int]) -> list[int]:
    if len(ids) != len(set(ids)):
        raise ValueError("Участник указан дважды")
    return ids


UserId = Annotated[int, Field(gt=0, le=MAX_INT32, strict=True)]
Members = Annotated[
    list[UserId], Field(max_length=1000), AfterValidator(unique_ids)
]


class TaskCreate(Input):
    member_ids: Members = Field(default_factory=list)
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
    member_ids: list[int]
    description: str


class TaskUpdate(Input):
    member_ids: Members | None = None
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


class TaskFilters(Input):
    type: TaskType | None = None
    status: Status | None = None
    author_id: int | None = Field(default=None, gt=0, le=MAX_INT32)
    date: Date | None = None
    page: int = Field(default=1, ge=1, le=MAX_INT32)
    size: int = Field(default=20, ge=1, le=100)


class TaskPage(BaseModel):
    items: list[TaskRead]
    total: int
    page: int
    size: int


class Board(BaseModel):
    planned: list[TaskCard] = Field(default_factory=list)
    in_progress: list[TaskCard] = Field(default_factory=list)
    done: list[TaskCard] = Field(default_factory=list)


class Statistics(BaseModel):
    total: int
    planned: int = 0
    in_progress: int = 0
    done: int = 0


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


class Refresh(Input):
    refresh_token: str


class PasswordChange(Input):
    old_password: Password
    new_password: Password
