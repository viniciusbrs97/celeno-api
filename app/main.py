from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app import exceptions
from app.api import (
    accesses,
    auth,
    diseases,
    doctor_invites,
    doctors,
    errors,
    feedbacks,
    follow_ups,
    invites,
    medications,
    patients,
    users,
)
from app.core import config, database
from app.domain import reception


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """A local install with LOCAL_USER_EMAIL and LOCAL_USER_PWD has their user before the first request."""
    if config.ENVIRONMENT == 'local' and config.LOCAL_USER_EMAIL and config.LOCAL_USER_PWD:
        async with database.SessionLocal() as session:
            await reception.User.create().create_local_user(session, config.LOCAL_USER_EMAIL, config.LOCAL_USER_PWD)
    yield


app = FastAPI(title='celeno-api', openapi_url='/openapi.json' if config.SHOW_DOCS else None, lifespan=lifespan)
# allow_credentials: the front sends our session cookie.
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=['*'], allow_headers=['*'])
app.add_exception_handler(exceptions.BusinessError, errors.business_error_handler)
app.add_exception_handler(RequestValidationError, errors.validation_error_handler)
for module in (accesses, auth, diseases, doctor_invites, doctors, feedbacks, follow_ups, invites, medications,
               patients, users):
    app.include_router(module.router)
