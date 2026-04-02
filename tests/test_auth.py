def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_register_and_login(client):
    # Register
    r = client.post("/api/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "password123",
    })
    assert r.status_code == 201
    data = r.json()
    assert data["username"] == "testuser"
    assert "USER" in data["roles"]

    # Login
    r = client.post("/api/auth/login", json={
        "username": "testuser",
        "password": "password123",
    })
    assert r.status_code == 200
    token = r.json()["token"]
    assert token

    # Get current user
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["username"] == "testuser"


def test_register_duplicate(client):
    client.post("/api/auth/register", json={
        "username": "dup_user",
        "email": "dup@example.com",
        "password": "password123",
    })
    r = client.post("/api/auth/register", json={
        "username": "dup_user",
        "email": "dup2@example.com",
        "password": "password123",
    })
    assert r.status_code == 409


def test_login_invalid_credentials(client):
    r = client.post("/api/auth/login", json={
        "username": "nonexistent",
        "password": "wrong",
    })
    assert r.status_code == 401
