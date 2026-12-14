class AppError(Exception):
    status_code: int = 500

    def __init__(
        self,
        code: str,
        detail: str,
        *,
        status_code: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        if status_code is not None:
            self.status_code = status_code
        self.code = code
        self.detail = detail
        self.headers = headers


class UnauthorizedError(AppError):
    status_code: int = 401

    def __init__(
        self,
        code: str,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        effective_headers = headers if headers is not None else {"WWW-Authenticate": "Bearer"}
        super().__init__(code=code, detail=detail, status_code=401, headers=effective_headers)


class NotFoundError(AppError):
    status_code: int = 404

    def __init__(
        self,
        code: str,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code=code, detail=detail, status_code=404, headers=headers)


class ConflictError(AppError):
    status_code: int = 409

    def __init__(
        self,
        code: str,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code=code, detail=detail, status_code=409, headers=headers)


class DomainValidationError(AppError):
    status_code: int = 422

    def __init__(
        self,
        code: str,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code=code, detail=detail, status_code=422, headers=headers)
