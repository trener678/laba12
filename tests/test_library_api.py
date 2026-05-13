from datetime import date, timedelta

from fastapi.testclient import TestClient


def test_book_crud_and_search(client: TestClient, admin_headers: dict[str, str], catalog: dict[str, int]):
    listed = client.get("/api/books?q=Roadside")
    detail = client.get(f"/api/books/{catalog['book_id']}")
    update = client.put(
        f"/api/books/{catalog['book_id']}",
        json={
            "title": "Roadside Picnic: Updated",
            "isbn": "978-0-02",
            "published_year": 1972,
            "total_copies": 4,
            "available_copies": 4,
            "author_id": catalog["author_id"],
            "category_id": catalog["category_id"],
        },
        headers=admin_headers,
    )

    assert listed.status_code == 200
    assert listed.json()[0]["title"] == "Roadside Picnic"
    assert detail.json()["author"]["name"] == "Arkady Strugatsky"
    assert update.status_code == 200
    assert update.json()["available_copies"] == 4


def test_book_validation_and_unique_constraints(client: TestClient, admin_headers: dict[str, str], catalog: dict[str, int]):
    invalid = client.post(
        "/api/books",
        json={
            "title": "Broken",
            "isbn": "bad",
            "published_year": 2024,
            "total_copies": 1,
            "available_copies": 2,
            "author_id": catalog["author_id"],
            "category_id": catalog["category_id"],
        },
        headers=admin_headers,
    )
    duplicate = client.post("/api/authors", json={"name": "Arkady Strugatsky"}, headers=admin_headers)
    missing = client.get("/api/books/999")

    assert invalid.status_code == 422
    assert duplicate.status_code == 409
    assert missing.status_code == 404


def test_reader_search_requires_staff_role(client: TestClient, admin_headers: dict[str, str], reader_headers: dict[str, str], catalog: dict[str, int]):
    forbidden = client.get("/api/readers", headers=reader_headers)
    allowed = client.get("/api/readers?q=CARD", headers=admin_headers)

    assert forbidden.status_code == 403
    assert allowed.status_code == 200
    assert allowed.json()[0]["full_name"] == "Dmitry Vanyaev"


def test_issue_and_return_book_with_overdue_fine(client: TestClient, admin_headers: dict[str, str], catalog: dict[str, int], db_session):
    issue = client.post(
        "/api/loans",
        json={
            "book_id": catalog["book_id"],
            "reader_id": catalog["reader_id"],
            "due_at": (date.today() + timedelta(days=7)).isoformat(),
        },
        headers=admin_headers,
    )
    book_after_issue = client.get(f"/api/books/{catalog['book_id']}").json()

    assert issue.status_code == 201
    assert book_after_issue["available_copies"] == 1

    loan_id = issue.json()["id"]
    # Make the loan overdue directly to test the domain rule deterministically.
    from library_app.models import Loan

    loan = db_session.get(Loan, loan_id)
    loan.due_at = date.today() - timedelta(days=3)
    db_session.commit()

    returned = client.post(f"/api/loans/{loan_id}/return", headers=admin_headers)
    fines = client.get("/api/fines?unpaid_only=true", headers=admin_headers)
    report = client.get("/api/reports/summary", headers=admin_headers)

    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"
    assert fines.json()[0]["amount"] == 7.5
    assert report.json()["unpaid_fines_total"] == 7.5


def test_loan_guards_no_copies_past_due_and_double_return(client: TestClient, admin_headers: dict[str, str], catalog: dict[str, int]):
    past_due = client.post(
        "/api/loans",
        json={"book_id": catalog["book_id"], "reader_id": catalog["reader_id"], "due_at": date.today().isoformat()},
        headers=admin_headers,
    )
    assert past_due.status_code == 422

    for _ in range(2):
        assert client.post(
            "/api/loans",
            json={
                "book_id": catalog["book_id"],
                "reader_id": catalog["reader_id"],
                "due_at": (date.today() + timedelta(days=5)).isoformat(),
            },
            headers=admin_headers,
        ).status_code == 201

    no_copies = client.post(
        "/api/loans",
        json={
            "book_id": catalog["book_id"],
            "reader_id": catalog["reader_id"],
            "due_at": (date.today() + timedelta(days=5)).isoformat(),
        },
        headers=admin_headers,
    )
    assert no_copies.status_code == 409

    loan_id = client.get("/api/loans?status=active", headers=admin_headers).json()[0]["id"]
    assert client.post(f"/api/loans/{loan_id}/return", headers=admin_headers).status_code == 200
    assert client.post(f"/api/loans/{loan_id}/return", headers=admin_headers).status_code == 409


def test_manual_fine_payment_and_delete_book_guard(client: TestClient, admin_headers: dict[str, str], catalog: dict[str, int]):
    fine = client.post(
        "/api/fines",
        json={"reader_id": catalog["reader_id"], "amount": 15.25, "reason": "Lost bookmark"},
        headers=admin_headers,
    )
    paid = client.post(f"/api/fines/{fine.json()['id']}/pay", headers=admin_headers)

    assert fine.status_code == 201
    assert paid.json()["is_paid"] is True

    loan = client.post(
        "/api/loans",
        json={
            "book_id": catalog["book_id"],
            "reader_id": catalog["reader_id"],
            "due_at": (date.today() + timedelta(days=5)).isoformat(),
        },
        headers=admin_headers,
    )
    blocked_active_delete = client.delete(f"/api/books/{catalog['book_id']}", headers=admin_headers)
    client.post(f"/api/loans/{loan.json()['id']}/return", headers=admin_headers)
    blocked_history_delete = client.delete(f"/api/books/{catalog['book_id']}", headers=admin_headers)
    clean_book = client.post(
        "/api/books",
        json={
            "title": "Clean deletion",
            "isbn": "978-clean",
            "published_year": 2024,
            "total_copies": 1,
            "available_copies": 1,
            "author_id": catalog["author_id"],
            "category_id": catalog["category_id"],
        },
        headers=admin_headers,
    )
    deleted = client.delete(f"/api/books/{clean_book.json()['id']}", headers=admin_headers)

    assert blocked_active_delete.status_code == 409
    assert blocked_history_delete.status_code == 409
    assert deleted.status_code == 204
