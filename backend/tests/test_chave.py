import json
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.cnpj import consultar_cnpj
from app.config import Settings
from app.db import Banco
from app.main import create_app
from app.parsers.chave import ChaveInvalida, decodificar_chave
from tests.conftest import FIXTURES
from tests.fakes import CalcFalsa

CHAVE_RS_65 = "43261011111111000111650010000012341000000016"
CHAVE_SC_65 = "42261011111111000111650010000043211000000028"
CHAVE_RS_55 = "43180906929383000163550010000000261000010301"
BB = json.loads((FIXTURES / "brasilapi" / "cnpj_00000000000191.json").read_text(encoding="utf-8"))


def test_decodifica_todos_os_campos():
    c = decodificar_chave(CHAVE_RS_55)
    assert c.chave == CHAVE_RS_55
    assert c.codigo_uf == "43" and c.uf == "RS"
    assert c.ano_mes == "2018-09"
    assert c.cnpj == "06929383000163"
    assert c.modelo == "55" and c.tipo_documento == "NF-e"
    assert c.serie == "1"
    assert c.numero == "26"
    assert c.tipo_emissao == "1"
    assert c.codigo_numerico == "00001030"
    assert c.dv == "1" and c.dv_valido is True


def test_aceita_espacos_e_rejeita_dv_errado():
    assert decodificar_chave(" ".join(CHAVE_SC_65[i:i + 4] for i in range(0, 44, 4))).tipo_documento == "NFC-e"
    with pytest.raises(ChaveInvalida):
        decodificar_chave(CHAVE_SC_65[:-1] + "9")
    with pytest.raises(ChaveInvalida):
        decodificar_chave("123")


def _transporte(contador: dict, svrs_html: bytes | None = None, cnpj_status: int = 200):
    def responder(req: httpx.Request) -> httpx.Response:
        contador[req.url.host] = contador.get(req.url.host, 0) + 1
        if req.url.host == "brasilapi.com.br":
            if cnpj_status != 200:
                return httpx.Response(cnpj_status, json={"message": "erro"})
            dados = dict(BB, cnpj=req.url.path.rsplit("/", 1)[-1])
            return httpx.Response(200, json=dados)
        if req.url.host == "dfe-portal.svrs.rs.gov.br" and svrs_html is not None:
            return httpx.Response(200, content=svrs_html, headers={"content-type": "text/html; charset=utf-8"})
        raise AssertionError(f"acesso proibido: {req.url}")

    return httpx.MockTransport(responder)


async def test_cnpj_com_cache(tmp_path):
    banco, contador = Banco(tmp_path / "t.db"), {}
    async with httpx.AsyncClient(transport=_transporte(contador)) as http:
        e1 = await consultar_cnpj("00000000000191", http, banco)
        e2 = await consultar_cnpj("00000000000191", http, banco)
    assert contador["brasilapi.com.br"] == 1
    assert e1 == e2
    assert e1.razao_social == "BANCO DO BRASIL SA"
    assert e1.nome_fantasia == "DIRECAO GERAL"
    assert e1.uf == "DF" and e1.municipio_ibge == "5300108"
    assert e1.regime_tributario == "LUCRO REAL"
    assert "ASA NORTE" in e1.endereco


@pytest.mark.parametrize("falha", ["404", "timeout"])
async def test_cnpj_falha_devolve_none(tmp_path, falha):
    def responder(req):
        if falha == "timeout":
            raise httpx.ReadTimeout("lento", request=req)
        return httpx.Response(404, json={"message": "CNPJ não encontrado"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as http:
        assert await consultar_cnpj("00000000000191", http, Banco(tmp_path / "t.db")) is None


async def test_cnpj_cache_expira(tmp_path):
    banco, contador = Banco(tmp_path / "t.db"), {}
    async with httpx.AsyncClient(transport=_transporte(contador)) as http:
        await consultar_cnpj("00000000000191", http, banco)
        await consultar_cnpj("00000000000191", http, banco, validade=timedelta(seconds=-1))
    assert contador["brasilapi.com.br"] == 2


def _client(tmp_path, contador, svrs_html=None):
    app = create_app(Settings(db_path=tmp_path / "t.db"), calculadora=CalcFalsa(),
                     http=httpx.AsyncClient(transport=_transporte(contador, svrs_html)))
    c = TestClient(app)
    c.__enter__()
    token = c.post("/auth/cadastro", json={"nome": "T", "email": "t@exemplo.com", "senha": "senha-de-teste"}).json()["token"]
    c.headers.update({"Authorization": f"Bearer {token}"})
    return c


def test_rota_chave_nfce_rs_completa_pelo_svrs(tmp_path):
    contador = {}
    html = (FIXTURES / "nfce" / "svrs_ficticia.html").read_bytes()
    c = _client(tmp_path, contador, html)
    resp = c.post("/notas/chave", json={"chave": CHAVE_RS_65})
    assert resp.status_code == 201, resp.text
    corpo = resp.json()
    assert contador == {"brasilapi.com.br": 1, "dfe-portal.svrs.rs.gov.br": 1}
    assert corpo["status"] == "processada"
    assert len(corpo["nota"]["itens"]) == 5
    assert corpo["chave_info"]["numero"] == "1234"
    assert corpo["nota"]["emitente"]["municipio_ibge"] == "5300108"  # veio do CNPJ
    assert corpo["impostos"]["premissas"]["regime"] == "lucro_real"  # regime declarado no CNPJ
    c.__exit__(None, None, None)


def test_rota_chave_outro_estado_so_mostra_o_que_a_chave_revela(tmp_path):
    contador = {}
    c = _client(tmp_path, contador)
    resp = c.post("/notas/chave", json={"chave": CHAVE_SC_65})
    assert resp.status_code == 200
    corpo = resp.json()
    assert contador == {"brasilapi.com.br": 1}  # nada de Sefaz de SC
    assert corpo["status"] == "parcial"
    assert corpo["id"] is None
    assert corpo["nota"]["origem"] == "chave"
    assert corpo["nota"]["itens"] == []
    assert corpo["nota"]["emitente"]["nome"] == "DIRECAO GERAL"
    assert corpo["nota"]["numero"] == "4321" and corpo["nota"]["serie"] == "1"
    assert corpo["chave_info"]["ano_mes"] == "2026-10"
    assert any("foto" in a for a in corpo["nota"]["avisos"])
    assert c.get("/notas").json() == []
    c.__exit__(None, None, None)


def test_rota_chave_invalida(tmp_path):
    c = _client(tmp_path, {})
    assert c.post("/notas/chave", json={"chave": "1234"}).status_code == 422
    c.__exit__(None, None, None)
