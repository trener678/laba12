from datetime import date
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from library_app.database import get_db, init_db
from library_app.models import Author, Book, Category, Fine, Loan, LoanStatus, Reader, Role, User
from library_app.schemas import (
    AuthorIn,
    AuthorOut,
    BookIn,
    BookOut,
    CategoryIn,
    CategoryOut,
    FineCreate,
    FineOut,
    LoanCreate,
    LoanOut,
    ReaderIn,
    ReaderOut,
    SummaryReport,
    Token,
    UserCreate,
    UserLogin,
    UserOut,
)
from library_app.security import create_access_token, hash_password, require_roles, verify_password

static_dir = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Library Management System", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=static_dir), name="static")


def _commit(db: Session, entity):
    try:
        db.add(entity)
        db.commit()
        db.refresh(entity)
        return entity
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Entity with unique fields already exists") from exc


def _get_or_404(db: Session, model, entity_id: int):
    entity = db.get(model, entity_id)
    if entity is None:
        raise HTTPException(status_code=404, detail=f"{model.__name__} not found")
    return entity


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> str:
    return (static_dir / "index.html").read_text(encoding="utf-8")


@app.post("/api/auth/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> Token:
    existing_users = db.scalar(select(func.count(User.id)))
    role = Role.admin if existing_users == 0 else Role.reader
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=role,
    )
    _commit(db, user)
    return Token(access_token=create_access_token(user), role=user.role)


@app.post("/api/auth/login", response_model=Token)
def login(payload: UserLogin, db: Session = Depends(get_db)) -> Token:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return Token(access_token=create_access_token(user), role=user.role)


@app.get("/api/admin/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.admin)),
) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)))


@app.post("/api/auth/promote/{user_id}", response_model=UserOut)
def promote_user(
    user_id: int,
    role: Role = Query(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(Role.admin)),
) -> User:
    user = _get_or_404(db, User, user_id)
    user.role = role
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/authors", response_model=AuthorOut, status_code=201)
def create_author(payload: AuthorIn, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    return _commit(db, Author(**payload.model_dump()))


@app.get("/api/authors", response_model=list[AuthorOut])
def list_authors(db: Session = Depends(get_db)):
    return list(db.scalars(select(Author).order_by(Author.name)))


@app.post("/api/categories", response_model=CategoryOut, status_code=201)
def create_category(payload: CategoryIn, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    return _commit(db, Category(**payload.model_dump()))


@app.get("/api/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return list(db.scalars(select(Category).order_by(Category.name)))


@app.post("/api/books", response_model=BookOut, status_code=201)
def create_book(payload: BookIn, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    _get_or_404(db, Author, payload.author_id)
    _get_or_404(db, Category, payload.category_id)
    return _commit(db, Book(**payload.model_dump()))


@app.get("/api/books", response_model=list[BookOut])
def list_books(q: str | None = None, db: Session = Depends(get_db)):
    query = select(Book).options(joinedload(Book.author), joinedload(Book.category)).order_by(Book.title)
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(Book.title.ilike(like), Book.isbn.ilike(like)))
    return list(db.scalars(query))


@app.get("/api/books/{book_id}", response_model=BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = db.scalar(select(Book).options(joinedload(Book.author), joinedload(Book.category)).where(Book.id == book_id))
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


@app.put("/api/books/{book_id}", response_model=BookOut)
def update_book(book_id: int, payload: BookIn, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    book = _get_or_404(db, Book, book_id)
    _get_or_404(db, Author, payload.author_id)
    _get_or_404(db, Category, payload.category_id)
    for key, value in payload.model_dump().items():
        setattr(book, key, value)
    db.commit()
    return get_book(book.id, db)


@app.delete("/api/books/{book_id}", status_code=204)
def delete_book(book_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    book = _get_or_404(db, Book, book_id)
    if db.scalar(select(func.count(Loan.id)).where(Loan.book_id == book_id)):
        raise HTTPException(status_code=409, detail="Book has loan history")
    db.delete(book)
    db.commit()


@app.post("/api/readers", response_model=ReaderOut, status_code=201)
def create_reader(payload: ReaderIn, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    return _commit(db, Reader(**payload.model_dump()))


@app.get("/api/readers", response_model=list[ReaderOut])
def list_readers(q: str | None = None, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    query = select(Reader).order_by(Reader.full_name)
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(Reader.full_name.ilike(like), Reader.card_number.ilike(like), Reader.email.ilike(like)))
    return list(db.scalars(query))


@app.post("/api/loans", response_model=LoanOut, status_code=201)
def issue_book(payload: LoanCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    book = _get_or_404(db, Book, payload.book_id)
    _get_or_404(db, Reader, payload.reader_id)
    if payload.due_at <= date.today():
        raise HTTPException(status_code=422, detail="Due date must be in the future")
    if book.available_copies <= 0:
        raise HTTPException(status_code=409, detail="No available copies")
    book.available_copies -= 1
    loan = Loan(book_id=payload.book_id, reader_id=payload.reader_id, due_at=payload.due_at)
    _commit(db, loan)
    return loan


@app.post("/api/loans/{loan_id}/return", response_model=LoanOut)
def return_book(loan_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    loan = _get_or_404(db, Loan, loan_id)
    if loan.status == LoanStatus.returned:
        raise HTTPException(status_code=409, detail="Loan already returned")
    loan.status = LoanStatus.returned
    loan.returned_at = date.today()
    loan.book.available_copies += 1
    overdue_days = (loan.returned_at - loan.due_at).days
    if overdue_days > 0:
        db.add(Fine(reader_id=loan.reader_id, loan_id=loan.id, amount=overdue_days * 2.5, reason="Overdue return"))
    db.commit()
    db.refresh(loan)
    return loan


@app.get("/api/loans", response_model=list[LoanOut])
def list_loans(status_filter: LoanStatus | None = Query(default=None, alias="status"), db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    query = select(Loan).order_by(Loan.id.desc())
    if status_filter:
        query = query.where(Loan.status == status_filter)
    return list(db.scalars(query))


@app.post("/api/fines", response_model=FineOut, status_code=201)
def create_fine(payload: FineCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    _get_or_404(db, Reader, payload.reader_id)
    if payload.loan_id is not None:
        _get_or_404(db, Loan, payload.loan_id)
    return _commit(db, Fine(**payload.model_dump()))


@app.get("/api/fines", response_model=list[FineOut])
def list_fines(unpaid_only: bool = False, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    query = select(Fine).order_by(Fine.created_at.desc())
    if unpaid_only:
        query = query.where(Fine.is_paid.is_(False))
    return list(db.scalars(query))


@app.post("/api/fines/{fine_id}/pay", response_model=FineOut)
def pay_fine(fine_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))):
    fine = _get_or_404(db, Fine, fine_id)
    fine.is_paid = True
    db.commit()
    db.refresh(fine)
    return fine


@app.get("/api/reports/summary", response_model=SummaryReport)
def summary_report(db: Session = Depends(get_db), _: User = Depends(require_roles(Role.librarian, Role.admin))) -> SummaryReport:
    today = date.today()
    unpaid_total = db.scalar(select(func.coalesce(func.sum(Fine.amount), 0)).where(Fine.is_paid.is_(False))) or 0
    paid_total = db.scalar(select(func.coalesce(func.sum(Fine.amount), 0)).where(Fine.is_paid.is_(True))) or 0
    return SummaryReport(
        books=db.scalar(select(func.count(Book.id))) or 0,
        readers=db.scalar(select(func.count(Reader.id))) or 0,
        active_loans=db.scalar(select(func.count(Loan.id)).where(Loan.status == LoanStatus.active)) or 0,
        overdue_loans=db.scalar(select(func.count(Loan.id)).where(Loan.status == LoanStatus.active, Loan.due_at < today)) or 0,
        unpaid_fines_total=round(float(unpaid_total), 2),
        paid_fines_total=round(float(paid_total), 2),
    )
