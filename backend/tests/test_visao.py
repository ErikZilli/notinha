from decimal import Decimal

import httpx
import pytest

from app.calculadora.client import CalculadoraClient
from app.config import Settings
from app.impostos.motor import comparar, premissas_padrao
from app.models import Item
from app.visao import ProvedorIndisponivel, ProvedorVisao, criar_provedor
from app.visao.demo import ProvedorDemo


def test_fabrica_devolve_demo():
    prov = criar_provedor("demo")
    assert isinstance(prov, ProvedorDemo)
    assert isinstance(prov, ProvedorVisao)
    assert prov.nome == "demo"


@pytest.mark.parametrize("nome", ["ollama", "anthropic"])
def test_provedores_sem_dependencias_indisponiveis(nome):
    with pytest.raises(ProvedorIndisponivel):
        criar_provedor(nome)


async def test_fabrica_ollama_com_http_e_calculadora():
    async with httpx.AsyncClient() as http:
        prov = criar_provedor("ollama", http=http, validador=CalculadoraClient("http://x", http))
    assert prov.nome == "ollama"


def test_provedor_desconhecido():
    with pytest.raises(ValueError):
        criar_provedor("chatgpt-pirata")


async def test_demo_le_cupom_ficticio():
    nota = await ProvedorDemo().ler_cupom(b"\x89PNG qualquer", "image/png")
    assert nota.origem == "foto"
    assert "FICTICI" in (nota.emitente.nome or "").upper()
    assert len(nota.itens) == 5
    assert sum(i.valor_total for i in nota.itens) == nota.total
    assert all(i.classificacao is not None for i in nota.itens)
    assert all(i.classificacao.estimativa for i in nota.itens)
    assert any("demo" in a.lower() for a in nota.avisos)


async def test_demo_recusa_imagem_vazia():
    with pytest.raises(ValueError):
        await ProvedorDemo().ler_cupom(b"", "image/png")


async def test_demo_classifica_por_palavra_chave():
    itens = [
        Item(numero=1, descricao="ARROZ TIO JOAO 5KG", valor_total=Decimal("1")),
        Item(numero=2, descricao="REFRIGERANTE GUARANA 2L", valor_total=Decimal("1")),
        Item(numero=3, descricao="PARAFUSO 3/8", valor_total=Decimal("1")),
    ]
    arroz, refri, parafuso = await ProvedorDemo().classificar_itens(itens)
    assert (arroz.ncm, arroz.c_class_trib, arroz.cst_ibscbs) == ("10063021", "200003", "200")
    assert (refri.ncm, refri.c_class_trib, refri.cst_ibscbs) == ("22021000", "000001", "000")
    assert 0 < arroz.confianca <= 1
    assert parafuso is None


@pytest.mark.calculadora
async def test_classificacoes_demo_aceitas_pela_calculadora_real(tmp_path):
    nota = await ProvedorDemo().ler_cupom(b"x", "image/jpeg")
    async with httpx.AsyncClient() as http:
        res = await comparar(nota, CalculadoraClient("http://localhost:8080", http),
                             premissas_padrao(Settings(db_path=tmp_path / "t.db")))
    assert res.itens_sem_calculo == 0, [i.avisos for i in res.itens]
