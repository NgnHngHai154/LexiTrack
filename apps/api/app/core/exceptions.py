from typing import Any

from fastapi import HTTPException


class AppError(HTTPException):
    def __init__(
        self,
        status_code: int,
        message: str,
        code: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        detail: dict[str, Any] = {"code": code, "message": message}
        if context:
            detail["context"] = context
        super().__init__(status_code=status_code, detail=detail)


class BadRequestError(AppError):
    def __init__(
        self, message: str, code: str = "BAD_REQUEST", context: dict[str, Any] | None = None
    ) -> None:
        super().__init__(400, message, code, context)


class UnauthorizedError(AppError):
    def __init__(
        self, message: str, code: str = "UNAUTHORIZED", context: dict[str, Any] | None = None
    ) -> None:
        super().__init__(401, message, code, context)


class ConflictError(AppError):
    def __init__(
        self, message: str, code: str = "CONFLICT", context: dict[str, Any] | None = None
    ) -> None:
        super().__init__(409, message, code, context)


class NotFoundError(AppError):
    def __init__(
        self, message: str, code: str = "NOT_FOUND", context: dict[str, Any] | None = None
    ) -> None:
        super().__init__(404, message, code, context)
