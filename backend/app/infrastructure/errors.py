"""Typed errors the server turns into replies.

Raise one of these from your code. The server answers with its `public_code` and
`public_message` and the HTTP status in `http_status`. The messages are written for the
person using the app: keep developer detail (keys, settings, stack traces) in your logs.
"""

from __future__ import annotations


class ErrorCode:
    NOT_IMPLEMENTED = "FURSAH_NOT_IMPLEMENTED"
    REQUEST_VALIDATION = "FURSAH_REQUEST_VALIDATION_ERROR"
    OPPORTUNITY_NOT_FOUND = "FURSAH_OPPORTUNITY_NOT_FOUND"
    DATA = "FURSAH_DATA_ERROR"
    TOOL = "FURSAH_TOOL_ERROR"
    MODEL = "FURSAH_MODEL_ERROR"
    MODEL_KEY_REJECTED = "FURSAH_MODEL_KEY_REJECTED"
    MODEL_RATE_LIMITED = "FURSAH_MODEL_RATE_LIMITED"
    MODEL_TIMEOUT = "FURSAH_MODEL_TIMEOUT"
    INVALID_MODEL_OUTPUT = "FURSAH_INVALID_MODEL_OUTPUT"
    VALIDATION = "FURSAH_VALIDATION_ERROR"
    ROUTE_NOT_FOUND = "FURSAH_ROUTE_NOT_FOUND"
    METHOD_NOT_ALLOWED = "FURSAH_METHOD_NOT_ALLOWED"
    INTERNAL = "FURSAH_INTERNAL_ERROR"


class FursahError(Exception):
    """Base class. The constructor's message is for logs; users see `public_message`."""

    public_code = ErrorCode.INTERNAL
    http_status = 503
    public_message = "The request could not be completed right now. Please try again later."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.public_message)


class DataAccessError(FursahError):
    public_code = ErrorCode.DATA
    public_message = "Opportunity data is unavailable right now. Please try again later."


class ToolExecutionError(FursahError):
    public_code = ErrorCode.TOOL
    public_message = "The search could not be completed right now. Please try again later."


class ModelExecutionError(FursahError):
    """The language model could not answer (network error, server error, refusal)."""

    public_code = ErrorCode.MODEL
    public_message = "The search service is temporarily unavailable. Please try again later."


class ModelKeyRejectedError(ModelExecutionError):
    """The model provider rejected the API key (HTTP 401). Retrying cannot help."""

    public_code = ErrorCode.MODEL_KEY_REJECTED


class ModelRateLimitedError(ModelExecutionError):
    """The model provider asked us to slow down (HTTP 429)."""

    public_code = ErrorCode.MODEL_RATE_LIMITED
    public_message = "The service is busy. Please try again in a moment."

    def __init__(self, message: str | None = None, retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


class ModelTimeoutError(ModelExecutionError):
    """The model did not answer within the time limit."""

    public_code = ErrorCode.MODEL_TIMEOUT
    http_status = 504
    public_message = "The search took too long. Please try again."


class InvalidModelOutputError(FursahError):
    """The model answered, but not in the structure the code asked for."""

    public_code = ErrorCode.INVALID_MODEL_OUTPUT
    http_status = 502
    public_message = "The search could not be completed right now. Please try again."


class EvidenceValidationError(FursahError):
    """A result named an opportunity, source or quote that the data does not support."""

    public_code = ErrorCode.VALIDATION
    public_message = "No reliable result could be produced for this search. Please try again."


class WorkflowTimeoutError(FursahError):
    """The whole search ran past its time limit."""

    http_status = 504
    public_message = "The search took too long. Please try again."


class RecordNotFound(FursahError):
    public_code = ErrorCode.OPPORTUNITY_NOT_FOUND
    http_status = 404
    public_message = "This opportunity was not found."
