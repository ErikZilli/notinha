from datetime import datetime
from decimal import Decimal

import httpx
import pytest

from app.parsers.nfce_qr import parse_qr_nfce
from app.parsers.svrs_html import HtmlNfceInvalido, parse_svrs_html
from app.svrs import BuscaNaoPermitida, ErroSefaz, buscar_nfce_svrs

CHAVE_RS = "43261011111111000111650010000012341000000016"
URL_RS = f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={CHAVE_RS}|3|1"


def test_parse_html_svrs_cabecalho(fixture_bytes):
    nota = parse_svrs_html(fixture_bytes("nfce/svrs_ficticia.html").decode("utf-8"))
    assert nota.origem == "qr"
    assert nota.modelo == "65"
    assert nota.uf == "RS"
    assert nota.chave == CHAVE_RS
    assert nota.emitente.nome == "MERCADO EXEMPLO FICTICIO LTDA"
    assert nota.emitente.cnpj == "11111111000111"
    assert nota.emitente.endereco == "RUA DOS TESTES, 100, CENTRO, Porto Alegre, RS"
    assert nota.data_emissao == datetime.fromisoformat("2026-10-15T10:05:30-03:00")
    assert nota.total == Decimal("83.42")
    assert nota.desconto == Decimal("1.00")
    assert nota.tributos_aproximados == Decimal("21.05")


def test_parse_html_svrs_itens(fixture_bytes):
    nota = parse_svrs_html(fixture_bytes("nfce/svrs_ficticia.html").decode("utf-8"))
    assert len(nota.itens) == 5
    banana = nota.itens[2]
    assert banana.numero == 3
    assert banana.descricao == "BANANA CATURRA KG"
    assert banana.codigo == "000303"
    assert banana.quantidade == Decimal("1.165")
    assert banana.unidade == "KG"
    assert banana.valor_unitario == Decimal("4.9871244635")
    assert banana.valor_total == Decimal("5.81")
    assert banana.ncm is None  # o HTML público não traz NCM
    assert sum(i.valor_total for i in nota.itens) == Decimal("84.42")


def test_parse_html_sem_itens(fixture_bytes):
    with pytest.raises(HtmlNfceInvalido):
        parse_svrs_html(fixture_bytes("nfce/svrs_erro.html").decode("utf-8"))


async def test_busca_svrs_com_transporte_falso(fixture_bytes):
    html = fixture_bytes("nfce/svrs_ficticia.html")
    pedidos: list[httpx.Request] = []

    def responder(req: httpx.Request) -> httpx.Response:
        pedidos.append(req)
        return httpx.Response(200, content=html, headers={"content-type": "text/html; charset=utf-8"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as client:
        nota = await buscar_nfce_svrs(parse_qr_nfce(URL_RS), client)
    assert len(pedidos) == 1
    assert pedidos[0].url.host == "dfe-portal.svrs.rs.gov.br"
    assert nota.chave == CHAVE_RS
    assert len(nota.itens) == 5


async def test_busca_recusa_outro_estado():
    qr = parse_qr_nfce("https://sat.sef.sc.gov.br/nfce/consulta?p=42261011111111000111650010000043211000000028|3|1")

    def proibido(req: httpx.Request) -> httpx.Response:  # pragma: no cover
        raise AssertionError("não pode acessar SC")

    async with httpx.AsyncClient(transport=httpx.MockTransport(proibido)) as client:
        with pytest.raises(BuscaNaoPermitida):
            await buscar_nfce_svrs(qr, client)


async def test_busca_nao_segue_redirect_para_fora():
    def redireciona(req: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://evil.example.com/"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(redireciona)) as client:
        with pytest.raises(ErroSefaz):
            await buscar_nfce_svrs(parse_qr_nfce(URL_RS), client)


async def test_busca_erro_http_vira_erro_sefaz():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(503))) as client:
        with pytest.raises(ErroSefaz):
            await buscar_nfce_svrs(parse_qr_nfce(URL_RS), client)
