import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.fakes import CalcFalsa

SENHA = "senha-forte-1"
FOTO = {"arquivo": ("cupom.png", b"\x89PNG\r\n\x1a\n", "image/png")}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFalsa())) as c:
        yield c


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _cadastrar(client, email="ana@exemplo.com", nome="Ana") -> str:
    resp = client.post("/auth/cadastro", json={"nome": nome, "email": email, "senha": SENHA})
    assert resp.status_code == 201, resp.text
    return resp.json()["token"]


def _demo(client) -> str:
    return client.post("/auth/demo").json()["token"]


def test_get_conta(client):
    t = _cadastrar(client)
    client.post("/notas/foto", files=FOTO, headers=_auth(t))
    corpo = client.get("/conta", headers=_auth(t)).json()
    assert corpo["nome"] == "Ana" and corpo["email"] == "ana@exemplo.com" and corpo["demo"] is False
    assert corpo["total_notas"] == 1
    assert corpo["criado_em"]
    assert "senha" not in str(corpo)


def test_conta_sem_token_401(client):
    assert client.get("/conta").status_code == 401


def test_patch_nome_sem_senha(client):
    t = _cadastrar(client)
    resp = client.patch("/conta", json={"nome": "  Ana Souza "}, headers=_auth(t))
    assert resp.status_code == 200, resp.text
    assert resp.json()["nome"] == "Ana Souza"


def test_patch_nome_vazio_422(client):
    t = _cadastrar(client)
    assert client.patch("/conta", json={"nome": " "}, headers=_auth(t)).status_code == 422


def test_patch_email_exige_senha_atual(client):
    t = _cadastrar(client)
    assert client.patch("/conta", json={"email": "nova@exemplo.com"}, headers=_auth(t)).status_code == 422
    resp = client.patch("/conta", json={"email": "nova@exemplo.com", "senha_atual": "errada123"}, headers=_auth(t))
    assert resp.status_code == 401
    resp = client.patch("/conta", json={"email": " Nova@Exemplo.com", "senha_atual": SENHA}, headers=_auth(t))
    assert resp.status_code == 200 and resp.json()["email"] == "nova@exemplo.com"
    login = client.post("/auth/login", json={"email": "nova@exemplo.com", "senha": SENHA})
    assert login.status_code == 200


def test_patch_email_duplicado_409(client):
    _cadastrar(client, email="bia@exemplo.com", nome="Bia")
    t = _cadastrar(client)
    resp = client.patch("/conta", json={"email": "BIA@exemplo.com", "senha_atual": SENHA}, headers=_auth(t))
    assert resp.status_code == 409


def test_patch_email_invalido_422(client):
    t = _cadastrar(client)
    assert client.patch("/conta", json={"email": "sem-arroba", "senha_atual": SENHA}, headers=_auth(t)).status_code == 422


def test_trocar_senha_derruba_tokens_antigos(client):
    t1 = _cadastrar(client)
    t2 = client.post("/auth/login", json={"email": "ana@exemplo.com", "senha": SENHA}).json()["token"]
    resp = client.put("/conta/senha", json={"senha_atual": SENHA, "senha_nova": "outra-senha-2"}, headers=_auth(t1))
    assert resp.status_code == 200, resp.text
    novo = resp.json()["token"]
    assert client.get("/conta", headers=_auth(t1)).status_code == 401
    assert client.get("/conta", headers=_auth(t2)).status_code == 401
    assert client.get("/conta", headers=_auth(novo)).status_code == 200
    assert client.post("/auth/login", json={"email": "ana@exemplo.com", "senha": SENHA}).status_code == 401
    assert client.post("/auth/login", json={"email": "ana@exemplo.com", "senha": "outra-senha-2"}).status_code == 200


def test_trocar_senha_atual_errada_401(client):
    t = _cadastrar(client)
    resp = client.put("/conta/senha", json={"senha_atual": "errada123", "senha_nova": "outra-senha-2"}, headers=_auth(t))
    assert resp.status_code == 401
    assert resp.json()["detail"] == "A senha atual não confere."
    assert client.get("/conta", headers=_auth(t)).status_code == 200


def test_trocar_senha_fraca_422(client):
    t = _cadastrar(client)
    resp = client.put("/conta/senha", json={"senha_atual": SENHA, "senha_nova": "curta"}, headers=_auth(t))
    assert resp.status_code == 422


def test_sair_invalida_token(client):
    t = _cadastrar(client)
    assert client.post("/auth/sair", headers=_auth(t)).status_code == 204
    assert client.get("/conta", headers=_auth(t)).status_code == 401


def test_apagar_conta_leva_notas_e_sessoes(client, tmp_path):
    import sqlite3

    t = _cadastrar(client)
    outro = _cadastrar(client, email="bia@exemplo.com", nome="Bia")
    client.post("/notas/foto", files=FOTO, headers=_auth(t))
    client.post("/notas/foto", files=FOTO, headers=_auth(outro))
    assert client.request("DELETE", "/conta", json={"senha": "errada123"}, headers=_auth(t)).status_code == 401
    assert client.request("DELETE", "/conta", json={"senha": SENHA}, headers=_auth(t)).status_code == 204
    assert client.get("/conta", headers=_auth(t)).status_code == 401
    assert client.post("/auth/login", json={"email": "ana@exemplo.com", "senha": SENHA}).status_code == 401
    with sqlite3.connect(tmp_path / "t.db") as con:
        assert con.execute("SELECT COUNT(*) FROM notas").fetchone()[0] == 1  # só a da Bia
        assert con.execute("SELECT COUNT(*) FROM usuarios WHERE email='ana@exemplo.com'").fetchone()[0] == 0
    assert client.get("/conta", headers=_auth(outro)).json()["total_notas"] == 1
    # o e-mail fica livre de novo
    _cadastrar(client)


@pytest.mark.parametrize("metodo,rota,corpo", [
    ("PATCH", "/conta", {"nome": "Hacker"}),
    ("PUT", "/conta/senha", {"senha_atual": "x" * 8, "senha_nova": "y" * 8}),
    ("DELETE", "/conta", {"senha": "x" * 8}),
])
def test_conta_demo_bloqueada(client, metodo, rota, corpo):
    t = _demo(client)
    resp = client.request(metodo, rota, json=corpo, headers=_auth(t))
    assert resp.status_code == 403
    assert "demonstração" in resp.json()["detail"]
    assert client.get("/conta", headers=_auth(t)).json()["demo"] is True


def test_sair_da_demo_nao_derruba_outros_visitantes(client):
    t1, t2 = _demo(client), _demo(client)
    assert client.post("/auth/sair", headers=_auth(t1)).status_code == 204
    assert client.get("/conta", headers=_auth(t1)).status_code == 401
    assert client.get("/conta", headers=_auth(t2)).status_code == 200


def test_apagar_nota(client):
    t, outro = _cadastrar(client), _cadastrar(client, email="bia@exemplo.com", nome="Bia")
    id_ = client.post("/notas/foto", files=FOTO, headers=_auth(t)).json()["id"]
    assert client.delete(f"/notas/{id_}", headers=_auth(outro)).status_code == 404
    assert client.delete(f"/notas/{id_}", headers=_auth(t)).status_code == 204
    assert client.get(f"/notas/{id_}", headers=_auth(t)).status_code == 404
    assert client.delete(f"/notas/{id_}", headers=_auth(t)).status_code == 404


def test_apagar_nota_demo_403(client):
    t = _demo(client)
    id_ = client.get("/notas", headers=_auth(t)).json()[0]["id"]
    assert client.delete(f"/notas/{id_}", headers=_auth(t)).status_code == 403


def test_busca_por_loja_e_item_sem_acento(client):
    t = _demo(client)
    todas = client.get("/notas", headers=_auth(t))
    assert int(todas.headers["X-Total-Count"]) == 4
    resp = client.get("/notas", params={"busca": "feijao"}, headers=_auth(t))  # item "Feijão preto"
    assert resp.status_code == 200 and 0 < int(resp.headers["X-Total-Count"]) <= 4
    loja = todas.json()[0]["loja"]
    assert int(client.get("/notas", params={"busca": loja.upper()[:6]}, headers=_auth(t)).headers["X-Total-Count"]) >= 1
    assert client.get("/notas", params={"busca": "xyz-nada"}, headers=_auth(t)).json() == []
    assert client.get("/notas", params={"busca": "100%_"}, headers=_auth(t)).json() == []  # curinga do LIKE escapado


@pytest.mark.parametrize("metodo", ["PATCH", "PUT", "DELETE"])
def test_cors_libera_metodos_novos(client, metodo):
    r = client.options("/conta", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": metodo,
                                          "Access-Control-Request-Headers": "authorization,content-type"})
    assert r.status_code == 200
    assert metodo in r.headers["access-control-allow-methods"]
