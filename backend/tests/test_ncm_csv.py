import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.fakes import CalcFalsa

FOTO = {"arquivo": ("cupom.png", b"\x89PNG\r\n\x1a\n", "image/png")}
INDICE = [
    {"ncm": "10063021", "folha": "Polido ou brunido", "posicao": "Arroz.", "subitem": "Arroz semibranqueado ou branqueado",
     "capitulo": "Cereais."},
    {"ncm": "10063011", "folha": "Parboilizado", "posicao": "Arroz.", "subitem": "", "capitulo": "Cereais."},
    {"ncm": "22021000", "folha": "Águas, incluindo as águas minerais e as águas gaseificadas, adicionadas de açúcar",
     "posicao": "Águas", "subitem": "", "capitulo": "Bebidas, líquidos alcoólicos e vinagres."},
]


@pytest.fixture
def client(tmp_path):
    (tmp_path / "ncm.json").write_text(json.dumps(INDICE, ensure_ascii=False), encoding="utf-8")
    s = Settings(db_path=tmp_path / "t.db", indice_ncm=tmp_path / "ncm.json")
    with TestClient(create_app(s, calculadora=CalcFalsa())) as c:
        t = c.post("/auth/cadastro", json={"nome": "Ana", "email": "ana@exemplo.com", "senha": "senha-forte-1"}).json()["token"]
        c.headers["Authorization"] = f"Bearer {t}"
        yield c


def test_ncm_por_codigo_com_pontos(client):
    r = client.get("/ncm", params={"busca": "1006.30"})
    assert r.status_code == 200
    assert [x["ncm"] for x in r.json()] == ["10063011", "10063021"]
    assert r.json()[1] == {"ncm": "10063021", "descricao": "Polido ou brunido",
                           "caminho": "Cereais › Arroz › Arroz semibranqueado ou branqueado"}


def test_ncm_por_texto_sem_acento(client):
    r = client.get("/ncm", params={"busca": "AGUAS acucar"})
    assert [x["ncm"] for x in r.json()] == ["22021000"]
    assert [x["ncm"] for x in client.get("/ncm", params={"busca": "arroz", "limite": 1}).json()] == ["10063011"]


def test_ncm_busca_curta_422_e_sem_login(client):
    assert client.get("/ncm", params={"busca": "a"}).status_code == 422
    del client.headers["Authorization"]
    assert client.get("/ncm", params={"busca": "arroz"}).status_code == 200


def test_notas_filtro_por_data(client):
    client.post("/notas/foto", files=FOTO)  # cupom demo de 15/10/2026 10:05 em SP
    total = lambda **p: client.get("/notas", params=p).headers["X-Total-Count"]  # noqa: E731
    assert total(de="2026-10-15", ate="2026-10-15") == "1"
    assert total(de="2026-10-16") == "0"
    assert total(ate="2026-10-14") == "0"
    assert total(de="2026-10-01", busca="arroz") == "1"
    assert client.get("/notas", params={"de": "15/10/2026"}).status_code == 422
    assert client.get("/notas", params={"de": "2026-10-20", "ate": "2026-10-10"}).status_code == 422


def test_csv_por_item(client):
    client.post("/notas/foto", files=FOTO)
    r = client.get("/notas.csv", params={"de": "2026-10-01"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert 'attachment; filename="notinha-notas.csv"' in r.headers["content-disposition"]
    assert r.content.startswith(b"\xef\xbb\xbf")
    linhas = r.content.decode("utf-8-sig").splitlines()
    assert linhas[0] == ("data;loja;cnpj;numero;item;nome;categoria;ncm;quantidade;unidade;valor_unitario;"
                         "valor_total;imposto_hoje;imposto_2027")
    assert len(linhas) == 1 + 5
    arroz = next(x for x in linhas if "ARROZ" in x).split(";")
    assert arroz[0] == "15/10/2026" and arroz[11] == "27,90" and "," in arroz[12]
    vazio = client.get("/notas.csv", params={"de": "2030-01-01"}).content.decode("utf-8-sig").splitlines()
    assert len(vazio) == 1


def test_csv_neutraliza_formula():
    from app.rotas.notas import _txt

    assert _txt("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert _txt("ARROZ") == "ARROZ"
