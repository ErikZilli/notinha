"""cClassTrib a partir do NCM que a própria nota já traz, pela tabela oficial da calculadora (sem IA).

Para cada NCM, pergunta à calculadora quais classificações de redução valem. Se nenhuma vale, é tributação
integral (000001). Se vale uma, ela é usada. Se valem várias, fica a de maior prioridade, com confiança menor.
É estimativa: alguns anexos ainda têm condição na descrição do produto que a tabela sozinha não confere.
"""
from typing import Protocol

from app.models import Categoria, Classificacao

DATA_TABELAS = "2027-03-10"
PADRAO = "000001"
EXPORTACAO = "410004"  # Exportações de bens e serviços (imunidade)
# Da redução maior para a menor; empate de anexo resolvido nesta ordem.
PRIORIDADE = ["200003", "200014", "200013", "200032", "200009", "200034", "200035", "200030", "200004"]
NOMES = {
    "200003": "cesta básica nacional (Anexo I, redução de 100%)",
    "200014": "hortícolas, frutas e ovos (Anexo XV, redução de 100%)",
    "200013": "absorventes e similares (redução de 100%)",
    "200032": "medicamentos (redução de 60%)",
    "200009": "medicamentos (redução)",
    "200034": "alimentos (Anexo VII, redução de 60%)",
    "200035": "higiene pessoal e limpeza (Anexo VIII, redução de 60%)",
    "200030": "dispositivos médicos (redução de 60%)",
    "200004": "redução de 60% por anexo",
}


# Classificações que a tabela oficial NÃO amarra a NCM (a calculadora aceita qualquer um): a natureza do
# produto decide. Aqui só valem nos capítulos onde esses produtos ficam.
SEM_LISTA_NA_TABELA = {
    "200009": ("3001", "3002", "3003", "3004", "3005", "3006"),
    "200032": ("3001", "3002", "3003", "3004", "3005", "3006"),
    "200013": ("9619",),
}


def ncm_compativel(c_class_trib: str, ncm: str) -> bool:
    prefixos = SEM_LISTA_NA_TABELA.get(c_class_trib)
    return prefixos is None or ncm.startswith(prefixos)


class Validador(Protocol):
    async def par_valido(self, ncm: str, c_class_trib: str, data: str) -> bool: ...


def categoria_por_ncm(ncm: str) -> Categoria:
    cap = int(ncm[:2]) if ncm[:2].isdigit() else 0
    if cap in (7, 8):
        return "hortifruti"
    if cap == 22:
        return "bebidas"
    if ncm.startswith("1905"):
        return "padaria"
    if 1 <= cap <= 24:
        return "alimentos"
    if cap == 33 or ncm.startswith(("3401", "9619")):
        return "higiene"
    if cap == 34:
        return "limpeza"
    return "outros"


class ClassificadorPorNcm:
    def __init__(self, validador: Validador) -> None:
        self._validador = validador
        self._cache: dict[str, Classificacao] = {}

    async def classificar(self, ncm: str, cfop: str | None = None) -> Classificacao:
        if cfop and cfop.startswith("7"):
            return Classificacao(fonte="tabela", ncm=ncm, c_class_trib=EXPORTACAO, cst_ibscbs="410", confianca=0.9,
                                 categoria=categoria_por_ncm(ncm), motivo="CFOP de exportação (7xxx): imune de CBS e IBS.")
        if ncm not in self._cache:
            validos = [c for c in PRIORIDADE
                       if ncm_compativel(c, ncm) and await self._validador.par_valido(ncm, c, DATA_TABELAS)]
            cat = categoria_por_ncm(ncm)
            if not validos:
                cls = Classificacao(fonte="tabela", ncm=ncm, c_class_trib=PADRAO, cst_ibscbs="000", confianca=0.7, categoria=cat,
                                    motivo="NCM da nota sem redução na tabela oficial: tributação integral.")
            else:
                c = validos[0]
                outros = f" Também aceita {', '.join(validos[1:])}." if len(validos) > 1 else ""
                cls = Classificacao(fonte="tabela", ncm=ncm, c_class_trib=c, cst_ibscbs=c[:3], confianca=0.7 if len(validos) == 1 else 0.5,
                                    categoria=cat, motivo=f"NCM da nota listado em {NOMES[c]} na tabela oficial.{outros}")
            self._cache[ncm] = cls
        return self._cache[ncm].model_copy()
