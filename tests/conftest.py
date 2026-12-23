import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import main, models
from app.api import dependencies
from app.core import config, database
from app.domain import accounts, reception
from app.infrastructure import auth

# The suite wipes tables: never let it near a real database.
if not config.DATABASE_URL.rsplit('/', 1)[-1].endswith('_test'):
    raise pytest.UsageError(f'DATABASE_URL must point to a *_test database, got {config.DATABASE_URL!r}')

TABLES = 'users'


@pytest.fixture
def anyio_backend() -> str:
    return 'asyncio'


@pytest.fixture(autouse=True)
def clean_identities():
    """The identity provider keeps its identities and sessions in this process (infrastructure/auth.py)."""
    yield
    auth.Authentication._identities.clear()
    auth.Authentication._sessions.clear()


@pytest.fixture
async def sessions():
    """Session factory on empty tables. NullPool: each test runs in its own event loop."""
    engine = create_async_engine(config.DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)
        await conn.execute(text(f'TRUNCATE {TABLES} RESTART IDENTITY CASCADE'))
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
async def session(sessions):
    async with sessions() as session:
        yield session


@pytest.fixture
async def anonymous_client(sessions):
    """The API with no one logged in: authentication runs for real."""
    async def test_session():
        async with sessions() as session:
            yield session

    main.app.dependency_overrides[database.get_session] = test_session
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url='http://test') as client:
        yield client
    main.app.dependency_overrides.clear()


@pytest.fixture
async def user(session) -> models.User:
    user = models.User(auth_id=uuid.uuid4(), name='Check', email='check@example.com')
    session.add(user)
    await session.commit()
    return user


@pytest.fixture
async def client(anonymous_client, user):
    """The API with `user` logged in, without going through the identity provider."""
    profile = accounts.users.UserEntity.create_with_instance(user).to_dict()
    main.app.dependency_overrides[dependencies.get_me] = lambda: reception.User.create(profile)
    return anonymous_client

