

PWD = "Abcdef123456!"
USER = {"name": "Maria Silva", "email": "maria@example.com", "password": PWD}


def login(client, email="maria@example.com", password=PWD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_and_login(client):
    assert client.post("/api/v1/auth/register", json=USER).status_code == 201
    r = login(client)
    assert r.status_code == 200 and r.json()["access_token"]


def test_weak_password_rejected_with_field_list(client):
    r = client.post("/api/v1/auth/register", json={**USER, "password": "curta"})
    assert r.status_code == 400
    assert r.json()["code"] == "VAL_001"
    assert r.json()["fields"][0]["field"] == "password"


def test_markup_in_name_rejected(client):
    r = client.post("/api/v1/auth/register", json={**USER, "name": "<script>x</script>"})
    assert r.status_code == 400


def test_duplicate_email(client):
    client.post("/api/v1/auth/register", json=USER)
    assert client.post("/api/v1/auth/register", json=USER).status_code == 409


def test_same_error_for_unknown_user_and_wrong_password(client):
    client.post("/api/v1/auth/register", json=USER)
    a = login(client, password="errada")
    b = login(client, email="ninguem@example.com")
    assert a.status_code == b.status_code == 401
    assert (a.json()["code"], a.json()["message"]) == (b.json()["code"], b.json()["message"])


def test_lockout_after_five_failures(client):
    client.post("/api/v1/auth/register", json=USER)
    for _ in range(5):
        assert login(client, password="errada").status_code == 401
    # conta bloqueada: nem a senha certa entra, e a resposta é a mesma de sempre
    r = login(client)
    assert r.status_code == 401 and r.json()["code"] == "AUTH_001"


def test_rate_limit(client):
    codes = [login(client, email="x@example.com").status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
