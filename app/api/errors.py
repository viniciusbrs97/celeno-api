import logging

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import exceptions
from app.api import camel

logger = logging.getLogger(__name__)


async def business_error_handler(request: Request, exc: exceptions.BusinessError) -> JSONResponse:
    """Every BusinessError becomes {errorCode, message} with the status the exception declares."""
    if exc.status >= 500:  # a service behind us failed: which one and why is not for the user, it stays in the log
        logger.warning('%s %s failed', request.method, request.url.path, exc_info=exc)
    content = {'errorCode': exc.error_code, 'message': str(exc)}
    if (units := getattr(exc, 'units', None)) is not None:  # DeletionNeedsConfirmation: what would go, for the front
        content['units'] = camel.to_camel(units)
    content |= camel.to_camel(getattr(exc, 'details', {}))  # whatever else the front asks about the refusal
    return JSONResponse(status_code=exc.status, content=content)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI's own answer without the input it repeats: it may be a password, or a NaN, which JSON does not have."""
    details = [{key: value for key, value in error.items() if key != 'input'} for error in exc.errors()]
    return JSONResponse(status_code=422, content={'detail': jsonable_encoder(details)})
