from decimal import Decimal

from app.impostos.por_ncm import ClassificadorPorNcm, categoria_por_ncm
from app.models import Item, Nota
from app.servico import classificar

VALIDOS = {("10063021", "200003"), ("30049099", "200032"), ("30049099", "200009"), ("10063021", "200013"), ("84714900", "200032")}


class Validador:
    def __init__(self) -> None:
        self.chamadas = 0

    async def par_valido(self, ncm: str, cct: str, data: str) -> bool:
        self.chamadas += 1
        return (ncm, cct) in VALIDOS


async def test_um_anexo_valido():
    c = await ClassificadorPorNcm(Validador()).classificar("10063021")
    assert (c.c_class_trib, c.cst_ibscbs, c.fonte, c.confianca, c.categoria) == ("200003", "200", "tabela", 0.7, "alimentos")
    assert "cesta básica" in c.motivo


async def test_nenhum_anexo_e_integral():
    c = await ClassificadorPorNcm(Validador()).classificar("22021000")
    assert (c.c_class_trib, c.cst_ibscbs, c.categoria) == ("000001", "000", "bebidas")


async def test_varios_anexos_fica_o_prioritario_com_confianca_menor():
    c = await ClassificadorPorNcm(Validador()).classificar("30049099")
    assert c.c_class_trib == "200032" and c.confianca == 0.5 and "200009" in c.motivo


async def test_cache_por_ncm():
    v = Validador()
    cls = ClassificadorPorNcm(v)
    await cls.classificar("10063021")
    n = v.chamadas
    await cls.classificar("10063021")
    assert v.chamadas == n


def test_categoria_por_ncm():
    assert categoria_por_ncm("08039000") == "hortifruti"
    assert categoria_por_ncm("19059090") == "padaria"
    assert categoria_por_ncm("34011190") == "higiene"
    assert categoria_por_ncm("34025000") == "limpeza"
    assert categoria_por_ncm("84714900") == "outros"


async def test_servico_classifica_nota_com_ncm_sem_ibscbs():
    class Ctx:
        calculadora = Validador()
        provedor = None

    nota = Nota(origem="xml", itens=[Item(numero=1, descricao="ARROZ", ncm="10063021", valor_total=Decimal("10"))])
    await classificar(Ctx(), nota)  # type: ignore[arg-type]
    assert nota.itens[0].classificacao.c_class_trib == "200003"
    assert nota.itens[0].categoria == "alimentos"


async def test_medicamento_e_absorvente_so_no_capitulo_certo():
    # a tabela aceita 200013/200032 para qualquer NCM; o classificador não
    assert (await ClassificadorPorNcm(Validador()).classificar("10063021")).c_class_trib == "200003"
    assert (await ClassificadorPorNcm(Validador()).classificar("84714900")).c_class_trib == "000001"


async def test_exportacao_pelo_cfop():
    c = await ClassificadorPorNcm(Validador()).classificar("85141000", cfop="7101")
    assert (c.c_class_trib, c.cst_ibscbs) == ("410004", "410")
