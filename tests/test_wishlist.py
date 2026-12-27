import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _register_and_login(client, username="alice", email="alice@example.com", password="password123"):
    resp = client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert resp.status_code == 201
    return resp.get_json()


def test_public_get_empty_list_returns_200_array(client):
    resp = client.get("/wishlist-items")
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_public_get_query_param_validation(client):
    assert client.get("/wishlist-items?priority=urgent").status_code == 400
    assert client.get("/wishlist-items?purchased=maybe").status_code == 400
    assert client.get("/wishlist-items?sort=unknown").status_code == 400
    assert client.get("/wishlist-items?limit=-5").status_code == 400


def test_public_get_single_item_400_and_404(client):
    assert client.get("/wishlist-items/not-an-int").status_code == 400
    assert client.get("/wishlist-items/999").status_code == 404


def test_post_requires_auth_and_validates_payload(client):
    # 401 when not logged in
    assert client.post("/wishlist-items", json={"title": "Headphones"}).status_code == 401

    _register_and_login(client)

    # 400 missing title or negative price
    assert client.post("/wishlist-items", json={}).status_code == 400
    assert client.post("/wishlist-items", json={"title": "Watch", "price": -10}).status_code == 400

    # 201 valid create
    resp = client.post(
        "/wishlist-items",
        json={"title": "Mechanical Keyboard", "price": 129.99, "priority": "high"},
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["title"] == "Mechanical Keyboard"
    assert data["price"] == 129.99
    assert data["priority"] == "high"
    assert data["purchased"] is False


def test_patch_and_delete_check_order_401_404_403_400(app):
    alice_client = app.test_client()
    bob_client = app.test_client()
    anon_client = app.test_client()

    _register_and_login(alice_client, "alice", "alice@example.com")
    _register_and_login(bob_client, "bob", "bob@example.com")

    created = alice_client.post(
        "/wishlist-items",
        json={"title": "Coffee Grinder", "price": 75.00},
    ).get_json()
    item_id = created["id"]

    # 1. Auth checked FIRST -> 401 (even on nonexistent ID)
    assert anon_client.patch("/wishlist-items/999", json={"title": "X"}).status_code == 401
    assert anon_client.delete("/wishlist-items/999").status_code == 401

    # 2. Missing item checked NEXT -> 404
    assert bob_client.patch("/wishlist-items/999", json={"title": "X"}).status_code == 404
    assert bob_client.delete("/wishlist-items/999").status_code == 404

    # 3. Ownership checked BEFORE body validation -> 403 (even with invalid payload)
    assert bob_client.patch(f"/wishlist-items/{item_id}", json={"price": -999}).status_code == 403
    assert bob_client.delete(f"/wishlist-items/{item_id}").status_code == 403

    # 4. Owner validation -> 400 on bad field, 200 on valid update
    assert alice_client.patch(f"/wishlist-items/{item_id}", json={"price": -5}).status_code == 400
    assert alice_client.patch(f"/wishlist-items/{item_id}", json={"bogus": 1}).status_code == 400

    patch_resp = alice_client.patch(
        f"/wishlist-items/{item_id}",
        json={"price": 64.50, "purchased": True},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.get_json()["price"] == 64.5
    assert patch_resp.get_json()["purchased"] is True

    # 5. Owner delete -> 204 (empty body) and subsequent GET -> 404
    del_resp = alice_client.delete(f"/wishlist-items/{item_id}")
    assert del_resp.status_code == 204
    assert del_resp.data == b""
    assert anon_client.get(f"/wishlist-items/{item_id}").status_code == 404