import pytest

from gpis.app import create_app

SUN, LAKE, ROOF, TREE = (520, 80), (450, 340), (125, 230), (248, 280)


def clicks(*pts):
    return {"clicks": [{"x": x, "y": y} for x, y in pts]}


@pytest.fixture
def client(tmp_path):
    app = create_app(str(tmp_path))
    app.config["TESTING"] = True
    return app.test_client()


def register(client, name="harish", pts=(SUN, LAKE, ROOF, TREE)):
    r = client.post("/register", data={"username": name, "sample": "landscape.png"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/register/select")
    assert client.get("/img/segmented").status_code == 200
    return client.post("/register/select", json=clicks(*pts))


def test_register_and_login(client):
    assert register(client).get_json()["ok"]
    r = client.post("/login/harish", json=clicks((500, 95), (470, 330), (130, 235), (250, 275)))
    assert r.get_json()["ok"]
    assert b"Welcome, harish" in client.get("/dashboard").data


def test_wrong_order_rejected(client):
    register(client)
    r = client.post("/login/harish", json=clicks(LAKE, SUN, ROOF, TREE))
    assert r.status_code == 401


def test_lockout_after_three_failures(client):
    register(client)
    for _ in range(3):
        assert client.post("/login/harish", json=clicks(SUN)).status_code == 401
    r = client.post("/login/harish", json=clicks(SUN, LAKE, ROOF, TREE))
    assert r.status_code == 403 and "locked" in r.get_json()["error"]


def test_too_few_clicks(client):
    r = register(client, pts=(SUN, LAKE))
    assert r.status_code == 400


def test_duplicate_username(client):
    register(client)
    r = client.post("/register", data={"username": "harish", "sample": "landscape.png"}, follow_redirects=True)
    assert b"already taken" in r.data


def test_hash_not_plaintext(client, tmp_path):
    import sqlite3
    register(client)
    (h,) = sqlite3.connect(tmp_path / "gpis.db").execute("SELECT password_hash FROM users").fetchone()
    assert "-" not in h.split("$")[-1][:5] and len(h) > 40
