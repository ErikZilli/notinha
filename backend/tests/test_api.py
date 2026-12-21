import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import FIXTURES
from tests.fakes import CalcFalsa, CalcFora

CHAVE_RS = "43261011111111000111650010000012341000000016"
CHAVE_SC = "42261011111111000111650010000043211000000028"


def _svrs_falso(pedidos: list) -> httpx.AsyncClient:
    html = (FIXTURES / "nfce" / "svrs_ficticia.html").read_bytes()

    def responder(req: httpx.Request) -> httpx.Response:
        pedidos.append(req)
        if req.url.host != "dfe-portal.svrs.rs.gov.br":
            raise AssertionError(f"acesso proibido a {req.url.host}")
        return httpx.Response(200, content=html, headers={"content-type": "text/html; charset=utf-8"})

    return httpx.AsyncClient(transport=httpx.MockTransport(responder))


@pytest.fixture
def pedidos():
    return []


@pytest.fixture
def client(tmp_path, pedidos):
    app = create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFalsa(), http=_svrs_falso(pedidos))
    with TestClient(app) as c:
        _logar(c)
        yield c


def _logar(c: TestClient) -> None:
    token = c.post("/auth/cadastro", json={"nome": "T", "email": "t@exemplo.com", "senha": "senha-de-teste"}).json()["token"]
    c.headers.update({"Authorization": f"Bearer {token}"})


def test_post_xml_e_get(client, fixture_bytes):
    resp = client.post("/notas/xml", files={"arquivo": ("n.xml", fixture_bytes("nfe/nfe_com_ibscbs_receita.xml"), "application/xml")})
    assert resp.status_code == 201, resp.text
    corpo = resp.json()
    assert resp.headers["location"] == f"/notas/{corpo['id']}"
    assert corpo["status"] == "processada"
    assert corpo["nota"]["chave"] == "21250911111111000111558890000000051003360290"
    assert corpo["nota"]["itens"][0]["ncm"] == "76071120"
    assert corpo["impostos"]["estimativa"] is True
    assert corpo["impostos"]["itens"][0]["fonte_classificacao"] == "nota"
    assert corpo["ficticia"] is False

    lido = client.get(f"/notas/{corpo['id']}")
    assert lido.status_code == 200
    assert lido.json()["nota"]["chave"] == corpo["nota"]["chave"]


def test_post_xml_invalido_422_problem(client):
    resp = client.post("/notas/xml", files={"arquivo": ("n.xml", b"<html/>", "application/xml")})
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["status"] == 422
    assert resp.json()["title"]


def test_post_xml_grande_demais(client):
    resp = client.post("/notas/xml", files={"arquivo": ("n.xml", b"<a>" + b" " * (5 * 1024 * 1024 + 1), "application/xml")})
    assert resp.status_code == 413


def test_post_qr_rs_busca_e_classifica(client, pedidos):
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|3|1"
    resp = client.post("/notas/qr", json={"url": url})
    assert resp.status_code == 201, resp.text
    corpo = resp.json()
    assert len(pedidos) == 1
    assert corpo["status"] == "processada"
    assert corpo["nota"]["origem"] == "qr"
    assert len(corpo["nota"]["itens"]) == 5
    arroz = corpo["nota"]["itens"][0]
    assert arroz["classificacao"]["ncm"] == "10063021"
    assert arroz["classificacao"]["estimativa"] is True
    assert corpo["impostos"]["itens_calculados"] == 5


def test_post_qr_sc_nao_acessa_e_devolve_422_com_chave(client, pedidos):
    resp = client.post("/notas/qr", json={"url": f"https://sat.sef.sc.gov.br/nfce/consulta?p={CHAVE_SC}|3|1"})
    assert resp.status_code == 422
    corpo = resp.json()
    assert pedidos == []
    assert "RS" in corpo["detail"]
    assert corpo["chave"] == CHAVE_SC
    assert corpo["uf"] == "SC"


def test_post_qr_invalido(client):
    resp = client.post("/notas/qr", json={"url": "https://x.gov.br/?p=123|2|1"})
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/problem+json")


def test_post_qr_regime_presumido(client):
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|3|1"
    resp = client.post("/notas/qr", json={"url": url, "regime": "lucro_presumido"})
    assert resp.json()["impostos"]["premissas"]["regime"] == "lucro_presumido"


def test_regime_invalido_422(client):
    url = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|3|1"
    assert client.post("/notas/qr", json={"url": url, "regime": "xyz"}).status_code == 422


def test_post_foto_demo(client):
    resp = client.post("/notas/foto", files={"arquivo": ("c.jpg", b"\xff\xd8\xff fake", "image/jpeg")})
    assert resp.status_code == 201, resp.text
    corpo = resp.json()
    assert corpo["nota"]["origem"] == "foto"
    assert corpo["impostos"]["itens_calculados"] == 5
    assert corpo["ficticia"] is True
    item = corpo["nota"]["itens"][0]
    assert item["categoria"] == "alimentos"
    assert item["nome"] == "Arroz branco tipo 1 (5 kg)"
    tratamentos = [i["tratamento_2027"] for i in corpo["impostos"]["itens"]]
    assert tratamentos == ["zero", "seletivo", "zero", "zero", "seletivo"]


def test_get_com_regime_recalcula(client):
    criado = client.post("/notas/foto", files={"arquivo": ("c.jpg", b"x", "image/jpeg")}).json()
    assert criado["impostos"]["premissas"]["regime"] == "lucro_real"
    resp = client.get(f"/notas/{criado['id']}?regime=lucro_presumido")
    assert resp.status_code == 200
    assert resp.json()["impostos"]["premissas"]["regime"] == "lucro_presumido"


def test_cors_libera_front_local(client):
    resp = client.options("/notas/qr", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_post_foto_nao_imagem(client):
    resp = client.post("/notas/foto", files={"arquivo": ("c.txt", b"oi", "text/plain")})
    assert resp.status_code == 415


def test_get_inexistente_404(client):
    resp = client.get("/notas/999")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("application/problem+json")


def test_calculadora_fora_ainda_salva(tmp_path, fixture_bytes):
    app = create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFora(), http=_svrs_falso([]))
    with TestClient(app) as c:
        _logar(c)
        resp = c.post("/notas/foto", files={"arquivo": ("c.png", b"\x89PNG", "image/png")})
    assert resp.status_code == 201
    assert any("indisponível" in a for a in resp.json()["impostos"]["avisos"])


def test_exemplo_nunca_grava(client):
    # o front chama na primeira visita (animação): não pode sujar a conta nova
    resp = client.post("/notas/exemplo")
    assert resp.status_code == 200
    assert resp.json()["id"] is None
    assert resp.json()["ficticia"] is True
    assert client.get("/notas").json() == []


def test_exemplo_na_demo_nao_grava(tmp_path):
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFalsa())) as c:
        token = c.post("/auth/demo").json()["token"]
        h = {"Authorization": f"Bearer {token}"}
        antes = len(c.get("/notas", headers=h).json())
        resp = c.post("/notas/exemplo", headers=h)
        assert resp.status_code == 200
        assert resp.json()["id"] is None
        assert resp.json()["impostos"]["itens_calculados"] == 5
        assert len(c.get("/notas", headers=h).json()) == antes


def test_listar_paginado_com_total(client):
    for _ in range(3):
        client.post("/notas/foto", files={"arquivo": ("c.png", b"\x89PNG\r\n\x1a\n", "image/png")})
    resp = client.get("/notas?limite=2&offset=0")
    assert len(resp.json()) == 2
    assert resp.headers["x-total-count"] == "3"
    assert set(resp.json()[0]) == {"id", "loja", "data_emissao", "qtd_itens", "total", "ficticia", "origem"}


def test_gastos_da_conta_demo(tmp_path):
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFalsa())) as c:
        h = {"Authorization": f"Bearer {c.post('/auth/demo').json()['token']}"}
        resp = c.get("/gastos", headers=h)
        assert resp.status_code == 200, resp.text
        g = resp.json()
        assert g["notas_lidas"] == 2
        assert float(g["total"]) > 0
        assert float(g["total_anterior_mesmo_periodo"]) >= 0
        assert {c_["categoria"] for c_ in g["categorias"]} >= {"alimentos", "bebidas"}
        assert any(p["produto"] == "Arroz branco tipo 1 (5 kg)" for p in g["precos"])
        assert g["dica"] is not None
        assert len(g["ultimas_notas"]) == 4
        assert c.get("/gastos?mes=2026-13", headers=h).status_code == 422


def test_exemplo_respeita_regime(client):
    resp = client.post("/notas/exemplo?regime=lucro_presumido")
    assert resp.json()["impostos"]["premissas"]["regime"] == "lucro_presumido"
    assert client.post("/notas/exemplo?regime=xyz").status_code == 422


def test_post_xml_nfse(client, fixture_bytes):
    resp = client.post("/notas/xml", files={"arquivo": ("s.xml", fixture_bytes("nfse/nfse_ficticia_cpf_retencoes.xml"), "application/xml")})
    assert resp.status_code == 201, resp.text
    corpo = resp.json()
    assert corpo["nota"]["modelo"] == "nfse"
    assert corpo["nota"]["servico"]["iss_valor"] == "50.00"
    assert corpo["nota"]["servico"]["tomador_documento"] == "CPF oculto"
    assert "11144477735" not in resp.text
    assert corpo["impostos"]["itens"][0]["nbs"] == "101011100"
