"""Normalização da descrição de cupom: maiúsculas sem acento, abreviações expandidas, sem medidas nem números."""
import re
import unicodedata

# Abreviações comuns de cupom (a chave já sem acento). Ordem não importa: troca por palavra inteira.
ABREVIACOES = {
    "REFRIG": "REFRIGERANTE", "REFRI": "REFRIGERANTE", "REF": "REFRIGERANTE", "BISC": "BISCOITO", "BISCT": "BISCOITO",
    "BOLAC": "BOLACHA", "SAB": "SABONETE", "DET": "DETERGENTE", "DETERG": "DETERGENTE", "AMAC": "AMACIANTE",
    "DESINF": "DESINFETANTE", "DESINFET": "DESINFETANTE", "ACHOC": "ACHOCOLATADO", "IOG": "IOGURTE",
    "MARG": "MARGARINA", "MAC": "MACARRAO", "MACAR": "MACARRAO", "FGO": "FRANGO", "FRG": "FRANGO", "BOV": "BOVINA",
    "QJO": "QUEIJO", "QUEJ": "QUEIJO", "MUSS": "MUSSARELA", "MUSSAR": "MUSSARELA", "PRES": "PRESUNTO",
    "REQ": "REQUEIJAO", "REQUEIJ": "REQUEIJAO", "CERV": "CERVEJA", "DESOD": "DESODORANTE", "SHAMP": "SHAMPOO",
    "XAMPU": "SHAMPOO", "COND": "CONDICIONADOR", "ABS": "ABSORVENTE", "FAR": "FARINHA", "FEIJ": "FEIJAO",
    "ACUC": "ACUCAR", "ACUCA": "ACUCAR", "LTE": "LEITE", "SALS": "SALSICHA", "LING": "LINGUICA", "MORT": "MORTADELA",
    "CHOC": "CHOCOLATE", "CHOCOL": "CHOCOLATE", "BEB": "BEBIDA", "LAC": "LACTEA", "CR": "CREME", "DENT": "DENTAL",
    "PAP": "PAPEL", "HIG": "HIGIENICO", "ESP": "ESPONJA", "SAQ": "SACO", "AG": "AGUA", "MIN": "MINERAL",
    "AZ": "AZEITE", "VIN": "VINAGRE", "TEMP": "TEMPERO", "MOL": "MOLHO", "EXT": "EXTRATO", "TOM": "TOMATE",
    "CAF": "CAFE", "TORR": "TORRADO", "INST": "INSTANTANEO", "ACHOCOL": "ACHOCOLATADO", "LIMP": "LIMPADOR",
    "MULTIUS": "MULTIUSO", "ALV": "ALVEJANTE", "AGSANIT": "AGUA SANITARIA", "PRESTOB": "PRESTOBARBA",
    "GASOL": "GASOLINA", "GAS": "GASOLINA", "ETAN": "ETANOL", "ALC": "ALCOOL", "OL": "OLEO", "SORV": "SORVETE",
    "PAO": "PAO", "FRANC": "FRANCES", "INTEG": "INTEGRAL", "DESN": "DESNATADO", "SEMID": "SEMIDESNATADO",
    "CX": "", "PCT": "", "PC": "", "UN": "", "UND": "", "UNID": "", "FD": "", "EMB": "", "GF": "", "PT": "",
}
PARADAS = {
    "DE", "DA", "DO", "DAS", "DOS", "COM", "SEM", "C", "S", "P", "E", "EM", "PARA", "TIPO", "KG", "G", "GR", "GRS",
    "ML", "L", "LT", "LTS", "LITRO", "LITROS", "MG", "UN", "CX", "PCT", "PACOTE", "FARDO", "GRANEL", "UNIDADE",
    "CAIXA", "FRASCO", "SACHE", "LATA", "PET", "VIDRO", "GARRAFA", "BANDEJA", "AO", "A", "O", "NA", "NO", "X",
}
_BIGRAMAS = {"SAB PO": "SABAO PO", "SABAO PO": "SABAO PO", "AGUA SANIT": "AGUA SANITARIA", "PAP HIG": "PAPEL HIGIENICO",
             "CR DENT": "CREME DENTAL", "OL SOJA": "OLEO SOJA", "GAS COMUM": "GASOLINA COMUM"}


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().upper()


def tokens(descricao: str) -> list[str]:
    t = re.sub(r"[^A-Z0-9 ]", " ", sem_acento(descricao))
    t = " " + re.sub(r"\s+", " ", t).strip() + " "
    for de, para in _BIGRAMAS.items():
        t = t.replace(f" {de} ", f" {para} ")
    saida: list[str] = []
    for p in t.split():
        if any(ch.isdigit() for ch in p):
            continue  # medidas, gramaturas e códigos
        p = ABREVIACOES.get(p, p)
        for q in p.split():
            if len(q) > 1 and q not in PARADAS:
                saida.append(q)
    return saida


def normalizar(descricao: str) -> str:
    return " ".join(tokens(descricao))


def chaves(descricao: str, maximo: int = 3) -> list[str]:
    """Prefixos de 3, 2 e 1 palavra, do mais específico ao mais geral."""
    t = tokens(descricao)
    return [" ".join(t[:k]) for k in range(min(maximo, len(t)), 0, -1)]
