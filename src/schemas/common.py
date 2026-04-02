from pydantic import BaseModel


class ErrorDetail(BaseModel):
    field: str | None = None
    issue: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] = []


class ErrorWrapper(BaseModel):
    error: ErrorResponse


class PaginationParams(BaseModel):
    page: int = 1
    page_size: int = 50


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
