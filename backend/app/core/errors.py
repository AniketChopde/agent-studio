from fastapi import HTTPException, status

class AgentStudioException(HTTPException):
    def __init__(self, status_code: int, detail: str, code: str = "ERROR"):
        super().__init__(status_code=status_code, detail={"code": code, "message": detail})

class NotFoundException(AgentStudioException):
    def __init__(self, resource: str, id_or_slug: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{resource} '{id_or_slug}' not found",
            code="NOT_FOUND",
        )

class ValidationException(AgentStudioException):
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
            code="VALIDATION_ERROR",
        )

class UnauthorizedException(AgentStudioException):
    def __init__(self, detail: str = "Invalid credentials"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            code="UNAUTHORIZED",
        )
