"""Decodificação da chave de acesso de 44 dígitos (NF-e, NFC-e e demais DF-e)."""
import re

from app.models import ChaveInfo
from app.parsers.nfce_qr import chave_valida
from app.parsers.nfe_xml import UF_POR_CODIGO

TIPOS = {"55": "NF-e", "65": "NFC-e", "57": "CT-e", "67": "CT-e OS", "58": "MDF-e", "59": "CF-e SAT"}


class ChaveInvalida(ValueError):
    pass


def decodificar_chave(texto: str) -> ChaveInfo:
    """Layout: cUF(2) AAMM(4) CNPJ(14) mod(2) serie(3) nNF(9) tpEmis(1) cNF(8) cDV(1)."""
    c = re.sub(r"\D", "", texto or "")
    if len(c) != 44:
        raise ChaveInvalida("a chave precisa ter 44 dígitos")
    if not chave_valida(c):
        raise ChaveInvalida("dígito verificador não confere")
    return ChaveInfo(
        chave=c,
        codigo_uf=c[0:2],
        uf=UF_POR_CODIGO.get(c[0:2]),
        ano_mes=f"20{c[2:4]}-{c[4:6]}",
        cnpj=c[6:20],
        modelo=c[20:22],
        tipo_documento=TIPOS.get(c[20:22], f"modelo {c[20:22]}"),
        serie=str(int(c[22:25])),
        numero=str(int(c[25:34])),
        tipo_emissao=c[34],
        codigo_numerico=c[35:43],
        dv=c[43],
        dv_valido=True,
    )
