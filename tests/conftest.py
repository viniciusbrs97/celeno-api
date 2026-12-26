import uuid
from decimal import Decimal
from functools import partial

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import main, models
from app.api import dependencies
from app.core import config, database
from app.domain import accounts, reception
from tests import kratos as fake

# The suite wipes tables: never let it near a real database.
if not config.DATABASE_URL.rsplit('/', 1)[-1].endswith('_test'):
    raise pytest.UsageError(f'DATABASE_URL must point to a *_test database, got {config.DATABASE_URL!r}')

TABLES = 'accesses, diseases, feedbacks, follow_ups, medications, patients, users'
DOCTOR_PASSWORD = 'segredo123'


@pytest.fixture
def anyio_backend() -> str:
    return 'asyncio'


@pytest.fixture(autouse=True)
def kratos(request, monkeypatch) -> fake.FakeKratos | None:
    """Every call to the identity provider reaches a fake of it, except in the tests marked real_kratos."""
    if request.node.get_closest_marker('real_kratos'):
        return None
    kratos = fake.FakeKratos()
    # The ASGI test client passes its own transport, which wins over this default.
    monkeypatch.setattr(httpx, 'AsyncClient', partial(httpx.AsyncClient, transport=httpx.MockTransport(kratos.answer)))
    return kratos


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
async def doctor(session, kratos) -> models.User:
    """The doctor, with her identity in the fake provider (password DOCTOR_PASSWORD)."""
    auth_id = kratos.add('doctor@example.com', DOCTOR_PASSWORD)
    doctor = models.User(auth_id=uuid.UUID(auth_id), name='Dra. Check', email='doctor@example.com', role='doctor')
    session.add(doctor)
    await session.commit()
    return doctor


@pytest.fixture
async def admin(session, kratos) -> models.User:
    """The admin, who registers the doctors, with an identity in the fake provider."""
    auth_id = kratos.add('admin@example.com')
    admin = models.User(auth_id=uuid.UUID(auth_id), name='Admin', email='admin@example.com', role='admin')
    session.add(admin)
    await session.commit()
    return admin


@pytest.fixture
async def client(anonymous_client, doctor):
    """The API with the doctor logged in, without going through the identity provider."""
    profile = accounts.users.UserEntity.create_with_instance(doctor).to_dict()
    main.app.dependency_overrides[dependencies.get_me] = lambda: reception.User.create(profile)
    return anonymous_client


@pytest.fixture
def log_in_as(anonymous_client, kratos):
    """log_in_as(user): the client carries the cookie of a session of that user, and the doctor of `client` is gone."""
    def log_in(user: models.User) -> httpx.AsyncClient:
        main.app.dependency_overrides.pop(dependencies.get_me, None)
        anonymous_client.cookies.clear()
        anonymous_client.cookies.set(config.SESSION_COOKIE, kratos.session_for(str(user.auth_id)))
        return anonymous_client
    return log_in


@pytest.fixture
async def patient(session, doctor) -> int:
    """A patient of the doctor, with no access yet; the email as typed, in mixed case."""
    patient = models.Patient(doctor_id=doctor.id, name='Maria Souza', email='Maria@Example.com',
                             height_m=Decimal('1.65'))
    session.add(patient)
    await session.commit()
    return patient.id


@pytest.fixture
async def patient_user(session, kratos, patient) -> models.User:
    """The patient's own access, as if they had accepted the invite."""
    auth_id = kratos.add('maria@example.com')
    user = models.User(auth_id=uuid.UUID(auth_id), name='Maria Souza', email='maria@example.com', role='patient')
    session.add(user)
    await session.flush()
    (await session.get(models.Patient, patient)).user_id = user.id
    await session.commit()
    return user


@pytest.fixture
async def other_doctor(session, kratos) -> models.User:
    auth_id = kratos.add('other@example.com')
    doctor = models.User(auth_id=uuid.UUID(auth_id), name='Dra. Outra', email='other@example.com', role='doctor')
    session.add(doctor)
    await session.commit()
    return doctor


@pytest.fixture
async def pen(session) -> int:
    pen = models.Medication(category='pen', name='Ozempic', route='subcutaneous', unit='mg',
                            concentrations=[Decimal('0.25'), Decimal('0.5'), Decimal(1)])
    session.add(pen)
    await session.commit()
    return pen.id
