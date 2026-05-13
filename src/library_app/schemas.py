from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from library_app.models import LoanStatus, Role


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    full_name: str
    role: Role
    is_active: bool


class AuthorIn(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    biography: str | None = Field(default=None, max_length=2000)


class AuthorOut(AuthorIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)


class CategoryOut(CategoryIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class BookIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    isbn: str = Field(min_length=3, max_length=32)
    published_year: int = Field(ge=1450, le=2100)
    total_copies: int = Field(ge=1, le=10_000)
    available_copies: int = Field(ge=0, le=10_000)
    author_id: int = Field(gt=0)
    category_id: int = Field(gt=0)

    @model_validator(mode="after")
    def available_not_greater_than_total(self):
        if self.available_copies > self.total_copies:
            raise ValueError("available_copies cannot exceed total_copies")
        return self


class BookOut(BookIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    author: AuthorOut
    category: CategoryOut


class ReaderIn(BaseModel):
    card_number: str = Field(min_length=3, max_length=40)
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40)


class ReaderOut(ReaderIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    registered_at: datetime


class LoanCreate(BaseModel):
    book_id: int = Field(gt=0)
    reader_id: int = Field(gt=0)
    due_at: date


class LoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    book_id: int
    reader_id: int
    issued_at: date
    due_at: date
    returned_at: date | None
    status: LoanStatus


class FineCreate(BaseModel):
    reader_id: int = Field(gt=0)
    loan_id: int | None = Field(default=None, gt=0)
    amount: float = Field(gt=0, le=100_000)
    reason: str = Field(min_length=3, max_length=255)


class FineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reader_id: int
    loan_id: int | None
    amount: float
    reason: str
    is_paid: bool
    created_at: datetime


class SummaryReport(BaseModel):
    books: int
    readers: int
    active_loans: int
    overdue_loans: int
    unpaid_fines_total: float
    paid_fines_total: float
