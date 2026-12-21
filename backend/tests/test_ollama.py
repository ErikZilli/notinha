import json
from decimal import Decimal

import httpx
import pytest

from app.models import Item
from app.visao.ollama import LISTA_FECHADA, ProvedorOllama

CUPOM_JSON = {
    "loja": "MERCADO BOM PRECO FICTICIO LTDA", "cnpj": "11.222.333/0001-81", "data_emissao": "14/12/2026 18:42:10",
    "total": 33.66,
    "itens": [
        {"descricao": "ARROZ PARBOILIZADO T1 5KG", "quantidade": 1, "unidade": "UN", "valor_unitario": 24.9, "valor_total": 24.9},
        {"descricao": "SABONETE ERVA DOCE 85G", "quantidade": 4, "unidade": "un", "valor_total": 8.76},
    ],
}


class ValidadorFalso:
    """Imita a tabela oficial: só alguns pares valem."""

    VALIDOS = {("10063021", "200003"), ("34011190", "200035"), ("34011190", "000001"), ("22021000", "000001"),
               ("33051000", "000001")}

    async def ncm_existe(self, ncm, data):
        return ncm in {n for n, _ in self.VALIDOS}

    async def par_valido(self, ncm, cct, data):
        return (ncm, cct) in self.VALIDOS

    async def classificacoes(self, data):
        return {c: f"descrição oficial {c}" for c in LISTA_FECHADA}


def _ollama(respostas: list[dict], pedidos: list):
    def responder(req: httpx.Request) -> httpx.Response:
        pedidos.append(json.loads(req.content))
        return httpx.Response(200, json={"message": {"role": "assistant", "content": json.dumps(respostas.pop(0))}})

    return httpx.AsyncClient(transport=httpx.MockTransport(responder))


async def test_ler_cupom_converte_para_nota():
    pedidos = []
    async with _ollama([CUPOM_JSON], pedidos) as http:
        nota = await ProvedorOllama(http, ValidadorFalso()).ler_cupom(b"\x89PNG", "image/png")
    p = pedidos[0]
    assert p["model"] == "qwen2.5vl:7b"
    assert p["stream"] is False
    assert p["format"]["type"] == "object"
    assert p["messages"][-1]["images"]  # imagem em base64
    assert nota.origem == "foto"
    assert nota.emitente.nome == "MERCADO BOM PRECO FICTICIO LTDA"
    assert nota.emitente.cnpj == "11222333000181"
    assert nota.data_emissao.isoformat() == "2026-12-14T18:42:10-03:00"
    assert nota.total == Decimal("33.66")
    assert nota.itens[1].unidade == "UN"
    assert nota.itens[1].valor_total == Decimal("8.76")
    assert nota.itens[1].valor_unitario == Decimal("2.19")  # calculado quando faltou
    assert nota.avisos == ["Lido por IA local (qwen2.5vl:7b): confira os valores."]


async def test_ler_cupom_avisa_quando_soma_nao_bate():
    ruim = dict(CUPOM_JSON, total=50.0)
    async with _ollama([ruim], []) as http:
        nota = await ProvedorOllama(http, ValidadorFalso()).ler_cupom(b"x", "image/jpeg")
    assert any("soma dos itens" in a for a in nota.avisos)


async def test_ler_cupom_resposta_invalida_vira_value_error():
    def responder(req):
        return httpx.Response(200, json={"message": {"content": "isso não é json"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as http:
        with pytest.raises(ValueError):
            await ProvedorOllama(http, ValidadorFalso()).ler_cupom(b"x", "image/png")


async def test_classificar_usa_lista_fechada_e_confere_na_tabela():
    resposta = {"itens": [
        {"numero": 1, "ncm": "10063021", "c_class_trib": "200003", "categoria": "alimentos", "confianca": 0.9,
         "motivo": "Arroz, cesta básica"},
        {"numero": 2, "ncm": "33051000", "c_class_trib": "200035", "categoria": "higiene", "confianca": 0.8,
         "motivo": "Shampoo, higiene"},
        {"numero": 3, "ncm": "12345678", "c_class_trib": "000001", "categoria": "outros", "confianca": 0.4,
         "motivo": "chute"},
    ]}
    pedidos = []
    itens = [Item(numero=n, descricao=d, valor_total=Decimal("1")) for n, d in
             [(1, "ARROZ T1 5KG"), (2, "SHAMPOO 350ML"), (3, "COISA ESTRANHA")]]
    async with _ollama([resposta], pedidos) as http:
        arroz, shampoo, coisa = await ProvedorOllama(http, ValidadorFalso()).classificar_itens(itens)

    schema = pedidos[0]["format"]
    enum = schema["properties"]["itens"]["items"]["properties"]["c_class_trib"]["enum"]
    assert set(enum) == set(LISTA_FECHADA)
    assert "descrição oficial 200003" in pedidos[0]["messages"][0]["content"]

    assert (arroz.ncm, arroz.c_class_trib, arroz.cst_ibscbs, arroz.confianca) == ("10063021", "200003", "200", 0.9)
    assert arroz.categoria == "alimentos" and arroz.estimativa is True
    # Par recusado pela tabela: cai para a alíquota padrão, com confiança baixa e motivo explicado.
    assert (shampoo.c_class_trib, shampoo.cst_ibscbs) == ("000001", "000")
    assert shampoo.confianca <= 0.3
    assert "200035" in shampoo.motivo
    # NCM que não existe: sem classificação.
    assert coisa is None


async def test_classificar_lista_vazia_nao_chama_modelo():
    async with _ollama([], []) as http:
        assert await ProvedorOllama(http, ValidadorFalso()).classificar_itens([]) == []
