import re
from datetime import date as Date
from datetime import datetime
from typing import Annotated, Literal, TypedDict

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    with_config,
)

from app.constants import MAX_INT32

TaskType = Literal["bug", "feature", "chore"]
Status = Literal["planned", "in_progress", "done"]
Text = Annotated[str, StringConstraints(pattern=r"^[^\x00]*$")]
Title = Annotated[
    Text,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]
Description = Annotated[Text, StringConstraints(max_length=2000)]


def schema_example(**fields) -> ConfigDict:
    return ConfigDict(json_schema_extra={"example": fields})


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReadModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int


def unique_ids(ids: list[int]) -> list[int]:
    if len(ids) != len(set(ids)):
        raise ValueError("Участник указан дважды")
    return ids


UserId = Annotated[int, Field(gt=0, le=MAX_INT32, strict=True)]
Members = Annotated[
    list[UserId], Field(max_length=1000), AfterValidator(unique_ids)
]


class TaskCreate(Input):
    model_config = schema_example(title="Исправить поиск", type="bug")

    member_ids: Members = Field(default_factory=list)
    title: Title
    description: Description = ""
    type: TaskType


class TaskCard(ReadModel):
    title: str
    type: TaskType
    status: Status
    author_id: int
    created_at: datetime


class TaskRead(TaskCard):
    member_ids: list[int]
    description: str


@with_config(
    extra="forbid",
    json_schema_extra={"minProperties": 1, "example": {"status": "done"}},
)
class TaskUpdate(TypedDict, total=False):
    member_ids: Members
    title: Title
    description: Description
    type: TaskType
    status: Status


class PageParams(Input):
    page: int = Field(default=1, ge=1, le=MAX_INT32)
    size: int = Field(default=20, ge=1, le=100)


class TaskFilters(PageParams):
    type: TaskType | None = None
    status: Status | None = None
    author_id: int | None = Field(default=None, gt=0, le=MAX_INT32)
    date: Date | None = None

    @field_validator("date", mode="before")
    @classmethod
    def check_date(cls, value):
        if isinstance(value, str) and not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
        ):
            raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД")
        return value


class Page(BaseModel):
    total: int
    page: int
    size: int


class TaskPage(Page):
    items: list[TaskRead]


class CommentInput(Input):
    model_config = schema_example(text="Исправил поиск. Можно проверять.")

    text: Annotated[
        Text,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=2000
        ),
    ]


class CommentRead(ReadModel):
    task_id: int
    author_id: int
    text: str
    created_at: datetime
    updated_at: datetime | None


class CommentPage(Page):
    items: list[CommentRead]


class NotificationFilters(PageParams):
    unread_only: bool = False


class NotificationRead(ReadModel):
    task_id: int | None
    message: str
    created_at: datetime
    read_at: datetime | None


class NotificationPage(Page):
    items: list[NotificationRead]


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
    Text, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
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
Password = Annotated[Text, StringConstraints(min_length=8, max_length=128)]


class Credentials(Input):
    model_config = schema_example(login="anna", password="example-42")

    login: Login
    password: Password


class Registration(Credentials):
    model_config = schema_example(
        login="anna",
        password="example-42",
        first_name="Анна",
        last_name="Иванова",
    )

    first_name: Name
    last_name: Name


class UserRead(ReadModel):
    login: str
    first_name: str
    last_name: str


class AccessToken(BaseModel):
    access_token: str


class Tokens(AccessToken):
    refresh_token: str


class Refresh(Input):
    model_config = schema_example(
        refresh_token="refresh_token из ответа POST /auth/login"
    )

    refresh_token: Text


class PasswordChange(Input):
    model_config = schema_example(
        old_password="example-42", new_password="example-43"
    )

    old_password: Password
    new_password: Password


class Recommendation(BaseModel):
    model_config = schema_example(
        task={
            "id": 7,
            "title": "Исправить поиск",
            "type": "bug",
            "status": "planned",
            "author_id": 1,
            "created_at": "2026-01-01T09:00:00Z",
        },
        completed_count=3,
        reason="Выполнено задач типа bug — 3",
    )

    task: TaskCard
    completed_count: int
    reason: str
