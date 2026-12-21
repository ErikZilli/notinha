import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.fakes import CalcFalsa


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFalsa())) as c:
        yield c


def _cadastrar(client, email="ana@exemplo.com", senha="senha-forte-1", nome="Ana"):
    return client.post("/auth/cadastro", json={"nome": nome, "email": email, "senha": senha})


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_cadastro_devolve_token_e_usuario(client):
    resp = _cadastrar(client, email="  Ana@Exemplo.com ")
    assert resp.status_code == 201, resp.text
    corpo = resp.json()
    assert len(corpo["token"]) >= 32
    assert corpo["usuario"]["email"] == "ana@exemplo.com"
    assert corpo["usuario"]["nome"] == "Ana"
    assert corpo["usuario"]["demo"] is False
    assert "senha" not in str(corpo)


def test_senha_guardada_com_argon2(client, tmp_path):
    import sqlite3

    _cadastrar(client)
    with sqlite3.connect(tmp_path / "t.db") as con:
        hash_ = con.execute("SELECT senha_hash FROM usuarios").fetchone()[0]
    assert hash_.startswith("$argon2id$")
    assert "senha-forte-1" not in hash_


def test_email_repetido_409(client):
    _cadastrar(client)
    resp = _cadastrar(client, email="ANA@exemplo.com")
    assert resp.status_code == 409
    assert resp.json()["detail"]


@pytest.mark.parametrize(
    "dados",
    [
        {"nome": "", "email": "a@b.com", "senha": "12345678"},
        {"nome": "A", "email": "sem-arroba", "senha": "12345678"},
        {"nome": "A", "email": "a@b.com", "senha": "curta"},
    ],
)
def test_cadastro_invalido_422(client, dados):
    resp = client.post("/auth/cadastro", json=dados)
    assert resp.status_code == 422
    assert isinstance(resp.json()["detail"], str)


def test_login_e_eu(client):
    _cadastrar(client)
    resp = client.post("/auth/login", json={"email": "ana@exemplo.com", "senha": "senha-forte-1"})
    assert resp.status_code == 200
    eu = client.get("/auth/eu", headers=_auth(resp.json()["token"]))
    assert eu.status_code == 200
    assert eu.json()["email"] == "ana@exemplo.com"


@pytest.mark.parametrize("email,senha", [("ana@exemplo.com", "errada-123"), ("nao@existe.com", "senha-forte-1")])
def test_login_errado_401_mensagem_igual(client, email, senha):
    _cadastrar(client)
    resp = client.post("/auth/login", json={"email": email, "senha": senha})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "E-mail ou senha incorretos."


@pytest.mark.parametrize("header", [None, "Bearer", "Bearer token-falso", "Basic abc"])
def test_sem_token_valido_401(client, header):
    headers = {"Authorization": header} if header else {}
    assert client.get("/auth/eu", headers=headers).status_code == 401
    assert client.get("/notas", headers=headers).status_code == 401


def test_sair_invalida_token(client):
    token = _cadastrar(client).json()["token"]
    assert client.post("/auth/sair", headers=_auth(token)).status_code == 204
    assert client.get("/auth/eu", headers=_auth(token)).status_code == 401


def test_usuario_nao_le_nota_de_outro(client):
    ana = _cadastrar(client).json()["token"]
    beto = _cadastrar(client, email="beto@exemplo.com", nome="Beto").json()["token"]
    criado = client.post("/notas/foto", headers=_auth(ana), files={"arquivo": ("c.jpg", b"x", "image/jpeg")})
    assert criado.status_code == 201
    id_ = criado.json()["id"]

    assert client.get(f"/notas/{id_}", headers=_auth(ana)).status_code == 200
    resp = client.get(f"/notas/{id_}", headers=_auth(beto))
    assert resp.status_code == 404  # não revela que a nota existe
    assert client.get("/notas", headers=_auth(beto)).json() == []
    assert len(client.get("/notas", headers=_auth(ana)).json()) == 1


def test_demo_entra_sem_cadastro_com_notas_de_exemplo(client):
    resp = client.post("/auth/demo")
    assert resp.status_code == 200
    corpo = resp.json()
    assert corpo["usuario"]["demo"] is True
    notas = client.get("/notas", headers=_auth(corpo["token"])).json()
    assert len(notas) >= 3
    assert all(n["ficticia"] for n in notas)


def test_demo_e_so_leitura(client):
    token = client.post("/auth/demo").json()["token"]
    resp = client.post("/notas/foto", headers=_auth(token), files={"arquivo": ("c.jpg", b"x", "image/jpeg")})
    assert resp.status_code == 403
    assert "demonstração" in resp.json()["detail"]
    assert client.post("/notas/qr", headers=_auth(token), json={"url": "x"}).status_code == 403
    # Recalcular em outro regime é leitura: pode.
    id_ = client.get("/notas", headers=_auth(token)).json()[0]["id"]
    assert client.get(f"/notas/{id_}?regime=lucro_presumido", headers=_auth(token)).status_code == 200


def test_demo_volta_ao_estado_original(client, tmp_path):
    import sqlite3

    t1 = client.post("/auth/demo").json()["token"]
    ids1 = [n["id"] for n in client.get("/notas", headers=_auth(t1)).json()]
    # Simula estrago na conta demo (ex.: bug que deixou gravar).
    with sqlite3.connect(tmp_path / "t.db") as con:
        con.execute("DELETE FROM notas WHERE id = ?", (ids1[0],))
    t2 = client.post("/auth/demo").json()["token"]
    notas2 = client.get("/notas", headers=_auth(t2)).json()
    assert len(notas2) == len(ids1)
    # Sessões demo continuam válidas em paralelo (vários recrutadores ao mesmo tempo).
    assert client.get("/auth/eu", headers=_auth(t1)).status_code == 200
