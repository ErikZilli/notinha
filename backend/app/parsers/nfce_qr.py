"""Parser da URL/chave do QR Code da NFC-e (versões 2 e 3 do Manual do QR Code)."""
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, unquote, urlsplit

from app.parsers.nfe_xml import UF_POR_CODIGO

# Só estes hosts são buscados pelo servidor (RS, sem captcha). Outros estados: só a chave.
HOSTS_BUSCAVEIS = frozenset({"dfe-portal.svrs.rs.gov.br"})


class QrInvalido(ValueError):
    """Texto não contém uma chave de NFC-e válida."""


@dataclass(frozen=True)
class QrNfce:
    chave: str
    versao: int | None
    ambiente: int | None
    contingencia: bool
    url: str | None
    host: str | None

    @property
    def uf(self) -> str | None:
        return UF_POR_CODIGO.get(self.chave[:2])

    @property
    def ano_mes(self) -> str:
        return f"20{self.chave[2:4]}-{self.chave[4:6]}"

    @property
    def cnpj_emitente(self) -> str:
        return self.chave[6:20]

    @property
    def modelo(self) -> str:
        return self.chave[20:22]

    @property
    def pode_buscar_no_servidor(self) -> bool:
        return self.url is not None and self.uf == "RS" and self.host in HOSTS_BUSCAVEIS


def chave_valida(chave: str) -> bool:
    """Confere tamanho e dígito verificador (módulo 11, pesos 2 a 9)."""
    if not re.fullmatch(r"\d{44}", chave):
        return False
    soma, peso = 0, 2
    for d in reversed(chave[:43]):
        soma += int(d) * peso
        peso = peso + 1 if peso < 9 else 2
    resto = soma % 11
    dv = 0 if resto < 2 else 11 - resto
    return dv == int(chave[43])


def _validar(chave: str) -> str:
    if not chave_valida(chave):
        raise QrInvalido("chave de acesso inválida")
    return chave


def parse_qr_nfce(texto: str) -> QrNfce:
    texto = (texto or "").strip()
    if not texto:
        raise QrInvalido("texto vazio")

    if not texto.lower().startswith(("http://", "https://")):
        digitos = re.sub(r"\D", "", texto)
        return QrNfce(_validar(digitos), None, None, False, None, None)

    partes_url = urlsplit(texto)
    params = parse_qs(partes_url.query, keep_blank_values=True)
    p = params.get("p", [None])[0]
    if not p:
        raise QrInvalido("URL sem parâmetro p")
    campos = unquote(p).split("|")
    chave = _validar(campos[0])
    try:
        versao = int(campos[1]) if len(campos) > 1 else None
        ambiente = int(campos[2]) if len(campos) > 2 else None
    except ValueError as exc:
        raise QrInvalido("versão ou ambiente inválidos") from exc

    # v2 online: chave|2|amb|idCSC|hash (5 campos); contingência tem 8.
    # v3 online: chave|3|amb (3 campos); contingência tem 8.
    if versao == 2:
        contingencia = len(campos) > 5
    elif versao == 3:
        contingencia = len(campos) > 3
    else:
        contingencia = False
    return QrNfce(chave, versao, ambiente, contingencia, texto, (partes_url.hostname or "").lower())
