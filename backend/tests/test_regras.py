"""Correção manual de item vira regra da conta para a mesma descrição."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.fakes import CalcFalsa

SENHA = "senha-forte-1"
FOTO = {"arquivo": ("cupom.png", b"\x89PNG\r\n\x1a\n", "image/png")}


class CalcComTabela(CalcFalsa):
    async def ncm_existe(self, ncm: str, data: str) -> bool:
        return ncm != "00000000"

    async def par_valido(self, ncm: str, cct: str, data: str) -> bool:
        return cct == "000001" or (ncm.startswith("1006") and cct == "200003")


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcComTabela())) as c:
        yield c


def _auth(c, email="ana@exemplo.com"):
    t = c.post("/auth/cadastro", json={"nome": "Ana", "email": email, "senha": SENHA}).json()["token"]
    return {"Authorization": f"Bearer {t}"}


def _item_arroz(nota: dict) -> int:
    return next(i["numero"] for i in nota["nota"]["itens"] if i["descricao"].startswith("ARROZ"))


def test_corrigir_item_recalcula_e_vira_regra(client):
    h = _auth(client)
    nota = client.post("/notas/foto", files=FOTO, headers=h).json()
    n = _item_arroz(nota)
    resp = client.patch(f"/notas/{nota['id']}/itens/{n}", json={"ncm": "10063011", "categoria": "alimentos",
                                                                  "nome": "Arroz parboilizado (5 kg)"}, headers=h)
    assert resp.status_code == 200, resp.text
    corpo = resp.json()
    item = next(i for i in corpo["nota"]["itens"] if i["numero"] == n)
    assert item["classificacao"]["ncm"] == "10063011"
    assert item["classificacao"]["c_class_trib"] == "200003"  # tirado da tabela
    assert item["classificacao"]["fonte"] == "usuario" and item["classificacao"]["confianca"] == 1.0
    assert item["nome"] == "Arroz parboilizado (5 kg)"
    imp = next(i for i in corpo["impostos"]["itens"] if i["numero"] == n)
    assert imp["fonte_classificacao"] == "usuario" and imp["ncm"] == "10063011"
    assert client.get(f"/notas/{nota['id']}", headers=h).json()["nota"]["itens"][n - 1]["classificacao"]["ncm"] == "10063011"
    # próxima nota com a mesma descrição já vem corrigida
    nova = client.post("/notas/foto", files=FOTO, headers=h).json()
    cls = next(i for i in nova["nota"]["itens"] if i["descricao"].startswith("ARROZ"))["classificacao"]
    assert (cls["ncm"], cls["fonte"]) == ("10063011", "usuario")
    assert "Corrigido por você" in cls["motivo"]


def test_regra_nao_vaza_para_outra_conta(client):
    h = _auth(client)
    nota = client.post("/notas/foto", files=FOTO, headers=h).json()
    client.patch(f"/notas/{nota['id']}/itens/{_item_arroz(nota)}", json={"ncm": "10063011"}, headers=h)
    outra = client.post("/notas/foto", files=FOTO, headers=_auth(client, "bia@exemplo.com")).json()
    cls = next(i for i in outra["nota"]["itens"] if i["descricao"].startswith("ARROZ"))["classificacao"]
    assert cls["fonte"] != "usuario"


def test_cclasstrib_invalido_para_o_ncm_422(client):
    h = _auth(client)
    nota = client.post("/notas/foto", files=FOTO, headers=h).json()
    r = client.patch(f"/notas/{nota['id']}/itens/1", json={"ncm": "22021000", "c_class_trib": "200003"}, headers=h)
    assert r.status_code == 422
    assert client.patch(f"/notas/{nota['id']}/itens/1", json={"ncm": "00000000"}, headers=h).status_code == 422
    assert client.patch(f"/notas/{nota['id']}/itens/1", json={"ncm": "123"}, headers=h).status_code == 422
    assert client.patch(f"/notas/{nota['id']}/itens/1", json={}, headers=h).status_code == 422


def test_item_ou_nota_de_outro_404_e_demo_403(client):
    h = _auth(client)
    nota = client.post("/notas/foto", files=FOTO, headers=h).json()
    assert client.patch(f"/notas/{nota['id']}/itens/99", json={"ncm": "10063011"}, headers=h).status_code == 404
    hb = _auth(client, "bia@exemplo.com")
    assert client.patch(f"/notas/{nota['id']}/itens/1", json={"ncm": "10063011"}, headers=hb).status_code == 404
    hd = {"Authorization": "Bearer " + client.post("/auth/demo").json()["token"]}
    id_demo = client.get("/notas", headers=hd).json()[0]["id"]
    assert client.patch(f"/notas/{id_demo}/itens/1", json={"ncm": "10063011"}, headers=hd).status_code == 403


def test_apagar_conta_leva_regras(client, tmp_path):
    import sqlite3

    h = _auth(client)
    nota = client.post("/notas/foto", files=FOTO, headers=h).json()
    client.patch(f"/notas/{nota['id']}/itens/{_item_arroz(nota)}", json={"ncm": "10063011"}, headers=h)
    client.request("DELETE", "/conta", json={"senha": SENHA}, headers=h)
    with sqlite3.connect(tmp_path / "t.db") as con:
        assert con.execute("SELECT COUNT(*) FROM regras_usuario").fetchone()[0] == 0
