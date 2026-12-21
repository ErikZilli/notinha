import json
from datetime import datetime
from decimal import Decimal

import httpx
import pytest

from app.calculadora.client import (
    AliquotasNominais,
    CalculadoraClient,
    CalculadoraIndisponivel,
    ImpostoSeletivoItem,
    ItemCalculo,
    OperacaoCalculo,
)
from tests.conftest import FIXTURES

ALIQ = AliquotasNominais(cbs=Decimal("10.4"), ibs_uf=Decimal("0.05"), ibs_mun=Decimal("0.05"))


def _operacao() -> OperacaoCalculo:
    return OperacaoCalculo(
        id="t1",
        dh_fato_gerador=datetime.fromisoformat("2027-03-10T10:00:00-03:00"),
        municipio="4314902",
        uf="RS",
        itens=[
            ItemCalculo(numero=1, ncm="10063021", cst="200", c_class_trib="200003",
                        base_calculo=Decimal("27.90"), quantidade=Decimal("1"), unidade="UN"),
            ItemCalculo(numero=2, ncm="22021000", cst="000", c_class_trib="000001",
                        base_calculo=Decimal("18.98"), quantidade=Decimal("2"), unidade="UN",
                        imposto_seletivo=ImpostoSeletivoItem(cst="200", c_class_trib="200007")),
        ],
        aliquotas=ALIQ,
    )


def _resposta(nome: str) -> bytes:
    return (FIXTURES / "calculadora" / nome).read_bytes()


def test_corpo_do_pedido_segue_contrato_da_receita():
    corpo = _operacao().para_json()
    assert corpo["dhFatoGerador"] == "2027-03-10T10:00:00-03:00"
    assert corpo["municipio"] == 4314902
    assert corpo["uf"] == "RS"
    i1, i2 = corpo["itens"]
    assert i1 == {
        "numero": 1, "ncm": "10063021", "cst": "200", "cClassTrib": "200003",
        "baseCalculo": 27.90, "quantidade": 1.0, "unidade": "UN",
        "aliquotasNominais": {"cbs": 10.4, "ibsEstadual": 0.05, "ibsMunicipal": 0.05},
    }
    assert i2["impostoSeletivo"] == {
        "cst": "200", "cClassTrib": "200007", "baseCalculo": 18.98, "quantidade": 2.0, "unidade": "UN",
    }
    assert i2["aliquotasNominais"]["impostoSeletivo"] == {"adValorem": 0.0}


async def test_calcular_le_resultado_por_item():
    pedidos = []

    def responder(req: httpx.Request) -> httpx.Response:
        pedidos.append(req)
        return httpx.Response(200, content=_resposta("resposta_arroz_refri_2027.json"),
                              headers={"content-type": "application/json"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as http:
        res = await CalculadoraClient("http://calc:8080", http).calcular(_operacao())

    assert str(pedidos[0].url) == "http://calc:8080/api/calculadora/observabilidade/regime-geral"
    assert json.loads(pedidos[0].content)["itens"][0]["ncm"] == "10063021"
    arroz, refri = res.itens
    assert arroz.numero == 1 and arroz.estado == "CALCULO_SIMULADO" and arroz.calculado
    assert arroz.v_cbs == Decimal("0.00") and arroz.v_ibs == Decimal("0.00")
    assert arroz.p_red_cbs == Decimal("100.00")
    assert refri.v_cbs == Decimal("1.97")
    assert refri.v_ibs == Decimal("0.02")
    assert refri.v_is == Decimal("0.00")
    assert refri.p_cbs == Decimal("10.40")
    assert res.total_cbs == Decimal("1.97")
    assert res.total_ibs == Decimal("0.02")


async def test_item_recusado_vira_erro_do_item():
    async with httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, content=_resposta("resposta_refri_sem_is_2027.json"))
    )) as http:
        res = await CalculadoraClient("http://calc:8080", http).calcular(_operacao())
    refri = res.itens[1]
    assert refri.calculado is False
    assert refri.estado == "INCONSISTENCIA_ENTRADA"
    assert refri.erros[0].codigo == "REG-013"
    assert "Imposto Seletivo" in refri.erros[0].detalhe
    assert refri.v_cbs is None


@pytest.mark.parametrize("falha", ["conexao", "500"])
async def test_calculadora_fora_do_ar(falha):
    def responder(req: httpx.Request) -> httpx.Response:
        if falha == "conexao":
            raise httpx.ConnectError("recusado", request=req)
        return httpx.Response(500, json={"title": "erro"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(responder)) as http:
        with pytest.raises(CalculadoraIndisponivel):
            await CalculadoraClient("http://calc:8080", http).calcular(_operacao())


@pytest.mark.calculadora
async def test_integracao_calculadora_real():
    """Roda só com: pytest -m calculadora (precisa de calculadora/setup.ps1 rodando)."""
    async with httpx.AsyncClient() as http:
        res = await CalculadoraClient("http://localhost:8080", http).calcular(_operacao())
    assert [i.estado for i in res.itens] == ["CALCULO_SIMULADO", "CALCULO_SIMULADO"]
    assert res.itens[0].v_cbs == Decimal("0.00")
    assert res.itens[1].v_cbs == Decimal("1.97")


def test_servico_vai_com_nbs_sem_quantidade():
    op = OperacaoCalculo(id="s", dh_fato_gerador=datetime.fromisoformat("2027-03-10T10:00:00-03:00"), municipio="4113700",
                         uf="PR", aliquotas=ALIQ, itens=[ItemCalculo(numero=1, ncm=None, nbs="101011100", cst="000",
                         c_class_trib="000001", base_calculo=Decimal("1000.00"), quantidade=Decimal("1"), unidade="UN")])
    item = op.para_json()["itens"][0]
    assert item["nbs"] == "101011100"
    assert "ncm" not in item and "quantidade" not in item
