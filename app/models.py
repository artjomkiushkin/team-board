from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    String,
    Table,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    login: Mapped[str] = mapped_column(String(40), unique=True)
    password_hash: Mapped[str]
    token_version: Mapped[int] = mapped_column(server_default="0")


task_members = Table(
    "task_members",
    Base.metadata,
    Column(
        "task_id", ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True
    ),
    Column("user_id", ForeignKey("users.id"), primary_key=True),
)


task_completions = Table(
    "task_completions",
    Base.metadata,
    Column(
        "task_id", ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True
    ),
    Column("user_id", ForeignKey("users.id"), primary_key=True),
)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "type IN ('bug', 'feature', 'chore')", name="task_type"
        ),
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'done')", name="task_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(2000), server_default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), server_default="planned")
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    members: Mapped[list[User]] = relationship(
        secondary=task_members, lazy="selectin", order_by=User.id
    )

    completed_by: Mapped[list[User]] = relationship(
        secondary=task_completions, lazy="raise", passive_deletes=True
    )

    @property
    def member_ids(self) -> list[int]:
        return [member.id for member in self.members]


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    task_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), index=True
    )
    message: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
