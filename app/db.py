from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.schemas import PageParams

engine = create_async_engine("postgresql+asyncpg://", hide_parameters=True)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


Database = Annotated[AsyncSession, Depends(get_db)]


async def paginate(db: AsyncSession, query: Select, params: PageParams):
    count = select(func.count()).select_from(query.order_by(None).subquery())
    total = await db.scalar(count)
    offset = (params.page - 1) * params.size
    items = await db.scalars(query.offset(offset).limit(params.size))
    return {
        "items": list(items),
        "total": total,
        "page": params.page,
        "size": params.size,
    }
