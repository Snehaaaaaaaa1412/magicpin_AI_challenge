import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger("vera")

class StaleVersionException(Exception):
    """
    Exception raised when an incoming context version is less than or equal 
    to the currently stored version in the State Store cache.
    """
    def __init__(self, current_version: int):
        self.current_version = current_version
        super().__init__(f"Stale context version. Current version is {current_version}.")


class ValidationException(Exception):
    """
    Exception raised when a composed message fails local validation constraints
    (e.g., contains taboo words, has incorrect CTA, or has ungrounded facts).
    """
    def __init__(self, reason: str, details: str = ""):
        self.reason = reason
        self.details = details
        super().__init__(f"Validation failure: {reason}. Details: {details}")


def setup_exception_handlers(app: FastAPI) -> None:
    """
    Registers custom exception handlers on the FastAPI application instance.
    Maps internal python exceptions to correct HTTP status codes to prevent
    unhandled 500 errors and protect the Operational Reliability score.
    """
    @app.exception_handler(StaleVersionException)
    async def stale_version_handler(request: Request, exc: StaleVersionException):
        logger.warning(
            f"Version conflict detected on {request.url.path}. "
            f"Incoming version is stale. Current cached version: {exc.current_version}"
        )
        return JSONResponse(
            status_code=409,
            content={
                "accepted": False,
                "reason": "stale_version",
                "current_version": exc.current_version
            }
        )

    @app.exception_handler(ValidationException)
    async def validation_handler(request: Request, exc: ValidationException):
        logger.error(
            f"Payload validation failed on {request.url.path}. "
            f"Reason: {exc.reason}. Details: {exc.details}"
        )
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "validation_failed",
                "details": exc.reason
            }
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.critical(
            f"Unhandled exception occurred on {request.url.path}. "
            f"Error details: {str(exc)}",
            exc_info=True
        )
        return JSONResponse(
            status_code=500,
            content={
                "accepted": False,
                "reason": "internal_server_error",
                "details": "An unexpected error occurred."
            }
        )
