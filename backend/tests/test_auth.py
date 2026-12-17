import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import Base, get_db
from app.main import app

TEST_ENGINE = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=TEST_ENGINE, autoflush=False, autocommit=False)


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=TEST_ENGINE)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=TEST_ENGINE)


def signup(client: TestClient, email: str = "dev@example.com", password: str = "secure-pass-123"):
    return client.post("/api/auth/signup", json={"email": email, "password": password})


def login(client: TestClient, email: str = "dev@example.com", password: str = "secure-pass-123"):
    return client.post("/api/auth/login", data={"username": email, "password": password})


def test_signup_creates_user_without_exposing_password(client):
    response = signup(client)
    assert response.status_code == 201
    assert response.json()["email"] == "dev@example.com"
    assert "hashed_password" not in response.json()


def test_signup_normalizes_email(client):
    response = signup(client, email="DEV@Example.com")
    assert response.status_code == 201
    assert response.json()["email"] == "dev@example.com"


def test_signup_rejects_duplicate_email(client):
    signup(client)
    response = signup(client)
    assert response.status_code == 409


def test_signup_validates_email_and_password_length(client):
    response = client.post("/api/auth/signup", json={"email": "not-an-email", "password": "short"})
    assert response.status_code == 422


def test_login_returns_bearer_token(client):
    signup(client)
    response = login(client)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_rejects_wrong_password(client):
    signup(client)
    response = login(client, password="incorrect-password")
    assert response.status_code == 401


def test_current_user_requires_authentication(client):
    response = client.get("/api/users/me")
    assert response.status_code == 401


def test_current_user_returns_signed_in_profile(client):
    signup(client)
    token = login(client).json()["access_token"]
    response = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "dev@example.com"
