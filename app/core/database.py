from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core import config

# hide_parameters: a failed statement goes to the log without its values (a comment, a weight, a name).
engine = create_async_engine(config.DATABASE_URL, hide_parameters=True)
# expire_on_commit=False: reading attributes after commit would trigger a lazy refresh (MissingGreenlet in async).
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
