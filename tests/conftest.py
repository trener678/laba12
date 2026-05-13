from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from library_app.database import Base, get_db
from library_app.main import app


@pytest.fixture
def db_session(tmp_path) -> Generator[Session, None, None]:
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def admin_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={"email": "admin@example.com", "full_name": "Admin User", "password": "password123"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def reader_headers(client: TestClient, admin_headers: dict[str, str]) -> dict[str, str]:
    response = client.post(
        "/api/auth/register",
        json={"email": "reader@example.com", "full_name": "Reader User", "password": "password123"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def catalog(client: TestClient, admin_headers: dict[str, str]) -> dict[str, int]:
    author = client.post("/api/authors", json={"name": "Arkady Strugatsky"}, headers=admin_headers).json()
    category = client.post("/api/categories", json={"name": "Science fiction"}, headers=admin_headers).json()
    book = client.post(
        "/api/books",
        json={
            "title": "Roadside Picnic",
            "isbn": "978-0-02",
            "published_year": 1972,
            "total_copies": 2,
            "available_copies": 2,
            "author_id": author["id"],
            "category_id": category["id"],
        },
        headers=admin_headers,
    ).json()
    reader = client.post(
        "/api/readers",
        json={"card_number": "CARD-1", "full_name": "Dmitry Vanyaev", "email": "dmitry@example.com"},
        headers=admin_headers,
    ).json()
    return {"author_id": author["id"], "category_id": category["id"], "book_id": book["id"], "reader_id": reader["id"]}
