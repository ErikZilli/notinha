from decimal import Decimal

from app.classificacao.dicionario import Dicionario
from app.classificacao.escolha import Escolha
from app.classificacao.pipeline import ClassificadorNcm, Configuracao
from app.classificacao.semantica import Candidato
from app.classificacao.texto import chaves, normalizar
from app.models import Item
from app.visao.ollama import ProvedorOllama

DIC = Dicionario({
    "REFRIGERANTE": ["22021000", 0.9, "2202", 0.95, 100],          # firme
    "ARROZ": ["10063021", 0.45, "1006", 0.94, 200],                # só a posição é firme
})


def test_normalizacao_de_cupom():
    assert normalizar("REFRIG COCA COLA 2L") == "REFRIGERANTE COCA COLA"
    assert normalizar("SAB PO OMO 1KG") == "SABAO PO OMO"
    assert normalizar("Pão francês kg") == "PAO FRANCES"
    assert chaves("ARROZ TIPO 1 5KG PARBOILIZADO") == ["ARROZ PARBOILIZADO", "ARROZ"]


def test_dicionario():
    s = DIC.buscar("REFRIG GUARANA 2L")
    assert s and s.firme and s.ncm == "22021000"
    a = DIC.buscar("ARROZ BRANCO 5KG")
    assert a and not a.firme and a.posicao == "1006"
    assert DIC.buscar("XPTO") is None


class SemFalso:
    def texto(self, ncm: str) -> str:
        return f"texto {ncm}"

    async def buscar(self, consultas, k=10, filtro=()):
        return [[Candidato("10061092", "arroz com casca", 0.6), Candidato("10063021", "arroz polido", 0.5),
                 Candidato("19041000", "cereal", 0.4)][:k] for _ in consultas]


class VizFalso(SemFalso):
    pass


class EscFalsa:
    def __init__(self) -> None:
        self.pedidos = []

    async def escolher(self, pedidos):
        self.pedidos += list(pedidos)
        return {p.numero: Escolha(p.candidatos[1][0], 0.8, "escolhido") for p in pedidos}


async def test_dicionario_firme_nao_chama_modelo():
    esc = EscFalsa()
    r = await ClassificadorNcm(DIC, SemFalso(), esc, vizinhos=VizFalso()).classificar(["REFRIG COLA 2L"])
    assert (r[0].ncm, r[0].camada) == ("22021000", "dicionario") and esc.pedidos == []


async def test_modelo_escolhe_entre_candidatos_com_dica_do_dicionario():
    esc = EscFalsa()
    r = await ClassificadorNcm(DIC, SemFalso(), esc, vizinhos=VizFalso()).classificar(["ARROZ BRANCO 5KG"])
    assert r[0].camada == "modelo" and r[0].ncm == "10063021"
    assert "1006" in esc.pedidos[0].dica
    assert "ex.: arroz com casca" in esc.pedidos[0].candidatos[0][1]  # texto oficial + exemplo real


async def test_sem_modelo_prefere_vizinho_na_posicao_do_dicionario():
    clf = ClassificadorNcm(DIC, SemFalso(), None, Configuracao(usar_modelo=False), vizinhos=VizFalso())
    r = await clf.classificar(["ARROZ BRANCO 5KG", "CEREAL MATINAL"])
    assert r[0].ncm == "10061092" and r[0].camada == "semantica"  # 1º vizinho já está em 1006
    assert r[1].ncm == "10061092"


async def test_modelo_fora_do_ar_cai_para_busca():
    class EscQuebrada:
        async def escolher(self, pedidos):
            raise ValueError("fora")

    r = await ClassificadorNcm(DIC, SemFalso(), EscQuebrada(), vizinhos=VizFalso()).classificar(["CEREAL"])
    assert r[0].camada == "semantica"


async def test_provedor_usa_camadas_e_tabela_para_cclasstrib():
    class Validador:
        async def par_valido(self, ncm, cct, data):
            return ncm.startswith("1006") and cct == "200003"

    clf = ClassificadorNcm(DIC, SemFalso(), EscFalsa(), vizinhos=VizFalso())
    prov = ProvedorOllama(None, Validador(), classificador=clf)  # type: ignore[arg-type]
    (c,) = await prov.classificar_itens([Item(numero=1, descricao="ARROZ BRANCO", valor_total=Decimal(1))])
    assert (c.ncm, c.c_class_trib, c.categoria) == ("10063021", "200003", "alimentos")
    assert "modelo de texto" in c.motivo and c.estimativa
