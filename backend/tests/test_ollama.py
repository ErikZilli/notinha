import json
from decimal import Decimal

import httpx
import pytest

from app.models import Item
from app.visao.ncm_busca import IndiceNcm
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


INDICE = IndiceNcm([
    {"ncm": "10063021", "folha": "Polido ou brunido", "posicao": "Arroz.", "subitem": "", "capitulo": "Cereais."},
    {"ncm": "10063011", "folha": "Parboilizado", "posicao": "Arroz.", "subitem": "", "capitulo": "Cereais."},
    {"ncm": "33051000", "folha": "Xampus", "posicao": "Preparações capilares.", "subitem": "", "capitulo": "Cosméticos"},
    {"ncm": "34011190", "folha": "Outros", "posicao": "Sabões", "subitem": "", "capitulo": "Sabões"},
])


async def test_classificar_em_tres_passos_de_lista_fechada():
    respostas = [
        {"itens": [{"numero": 1, "termos": "arroz polido"}, {"numero": 2, "termos": "xampus preparações capilares"},
                   {"numero": 3, "termos": "coisa"}]},
        {"itens": [
            {"numero": 1, "ncm": "10063021", "confianca": 0.9, "motivo": "Arroz polido."},
            {"numero": 2, "ncm": "33051000", "confianca": 0.8, "motivo": "Xampu."},
            {"numero": 3, "ncm": "99999999", "confianca": 0.9, "motivo": "inventado"},  # fora da lista: descartado
        ]},
        {"itens": [
            {"numero": 1, "c_class_trib": "200003", "categoria": "alimentos", "confianca": 0.95, "motivo": "Cesta básica."},
            {"numero": 2, "c_class_trib": "200035", "categoria": "higiene", "confianca": 0.7, "motivo": "Higiene."},
        ]},
    ]
    pedidos = []
    itens = [Item(numero=n, descricao=d, valor_total=Decimal("1")) for n, d in
             [(1, "ARROZ T1 5KG"), (2, "SHAMPOO 350ML"), (3, "COISA ESTRANHA")]]
    async with _ollama(respostas, pedidos) as http:
        arroz, shampoo, coisa = await ProvedorOllama(http, ValidadorFalso(), indice=INDICE).classificar_itens(itens)

    assert "10063021" in pedidos[1]["messages"][0]["content"]  # candidatos vieram do índice
    assert "descrição oficial 200003" in pedidos[2]["messages"][0]["content"]
    assert pedidos[2]["format"]["properties"]["itens"]["items"]["properties"]["c_class_trib"]["enum"] == LISTA_FECHADA
    assert (arroz.ncm, arroz.c_class_trib, arroz.cst_ibscbs, arroz.confianca) == ("10063021", "200003", "200", 0.9)
    assert arroz.categoria == "alimentos" and arroz.estimativa is True
    # 200035 não vale para 33051000 na tabela: fica a padrão, com confiança baixa.
    assert (shampoo.ncm, shampoo.c_class_trib, shampoo.cst_ibscbs) == ("33051000", "000001", "000")
    assert shampoo.confianca <= 0.3
    assert coisa is None


async def test_classificar_sem_indice_nao_classifica():
    async with _ollama([], []) as http:
        res = await ProvedorOllama(http, ValidadorFalso()).classificar_itens([Item(numero=1, descricao="A", valor_total=Decimal(1))])
    assert res == [None]


async def test_classificar_lista_vazia_nao_chama_modelo():
    async with _ollama([], []) as http:
        assert await ProvedorOllama(http, ValidadorFalso()).classificar_itens([]) == []
