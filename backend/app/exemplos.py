"""Catálogo dos exemplos públicos reunidos em backend/exemplos/publicos (fontes e licenças no FONTES.md de lá).

Os links de QR de NFC-e do RS do FONTES.md ficam de fora: vêm de repositórios sem licença e a nota
do levantamento diz para não redistribuir em produto.
"""
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.models import Nota
from app.parsers.nfe_xml import NotaInvalida
from app.parsers.xml_nota import parse_xml_nota

TipoExemplo = Literal["NF-e", "NFC-e", "NFS-e"]
NFELIB = "https://github.com/akretion/nfelib/blob/master/nfelib/"


@dataclass(frozen=True)
class EntradaCatalogo:
    id: str
    arquivo: str
    tipo: TipoExemplo
    titulo: str
    fonte: str
    fonte_url: str
    destaque: str
    formato: Literal["xml", "foto"] = "xml"


CATALOGO: tuple[EntradaCatalogo, ...] = (
    EntradaCatalogo(
        "nfe-sp-alimentos", "nfe/nfe-sp-alimentos-6itens.xml", "NF-e", "Atacado de alimentos naturais (SP)",
        "akretion/nfelib, XML de exemplo (MIT)", NFELIB + "nfe/samples/v4_0/leiauteNFe/35180834128745000152550010000474281920007498-nfe.xml",
        "6 alimentos (quinoa, granola, grãos, matcha): mostra cesta básica com imposto zero e redução de 60% em 2027."),
    EntradaCatalogo(
        "nfe-am-2027", "nfe/nfe-am-2027-ibscbs.xml", "NF-e", "Nota já datada de 2027 (homologação, fictícia)",
        "Hercules-NET/ZeusFiscal, teste da NT 2025.002 (LGPL-2.1)",
        "https://github.com/Hercules-NET/ZeusFiscal/blob/master/NFe.Utils.Testes/NT2025002.Base.xml",
        "Traz CBS de R$ 9,00 e IBS de R$ 0,10 sobre R$ 100 já preenchidos na nota: a conta de 2027 de verdade."),
    EntradaCatalogo(
        "nfe-pa-reforma", "nfe/nfe-pa-reforma-ibscbs-is.xml", "NF-e", "Leiaute da reforma com Imposto Seletivo (PA)",
        "akretion/nfelib, XML de exemplo (MIT)", NFELIB + "nfe/samples/v4_0/leiauteNFe/nfe_reforma_tributaria.xml",
        "Grupo IBS/CBS e Imposto Seletivo no mesmo item, com ICMS-ST: o leiaute novo completo."),
    EntradaCatalogo(
        "nfe-sc-exportacao", "nfe/nfe-sc-exportacao-fornos.xml", "NF-e", "Exportação de fornos industriais (SC)",
        "akretion/nfelib, XML de exemplo (MIT)", NFELIB + "nfe/samples/v4_0/leiauteNFe/42220575277525000178550030000292481295366801-procNFe.xml",
        "Exportação tem imunidade: sem CBS nem IBS na saída."),
    EntradaCatalogo(
        "nfe-pr-informatica", "nfe/nfe-pr-homologacao-informatica.xml", "NF-e", "Item de informática (PR, homologação)",
        "akretion/nfelib, XML de exemplo (MIT)", NFELIB + "nfe/samples/v4_0/leiauteNFe/41170706117473000150550010000463202612756525-procNFe.xml",
        "Um item só, alíquota cheia: o caso mais simples para comparar hoje e 2027."),
    EntradaCatalogo(
        "nfse-sc-software", "nfse/nfse-sc-2026-ibscbs.xml", "NFS-e", "Desenvolvimento de software (SC, 2026)",
        "akretion/nfelib, NFS-e de exemplo (MIT)", NFELIB + "nfse/samples/v1_0/nfse-ibscbs.xml",
        "Serviço de R$ 1.000 com ISS e a CBS de teste de 2026 (0,9%): ISS fica, PIS/Cofins vira CBS."),
    EntradaCatalogo(
        "dps-locacao-2026", "nfse/dps-2026-ibscbs-ajustebc.xml", "NFS-e", "Locação de imóvel com ajuste de base (DPS, 2026)",
        "Unimake/Uninfe, exemplo da NFS-e nacional 1.01 (MIT)",
        "https://github.com/Unimake/Uninfe/blob/master/exemplos%20xml/NFSe/NACIONAL/1.01/DPS-AjusteBC.xml",
        "Pedido de emissão com grupo IBS/CBS e ajuste da base de cálculo na locação de imóvel."),
    EntradaCatalogo(
        "dps-iss-2023", "nfse/dps-regime-normal-iss.xml", "NFS-e", "Serviço só com ISS (DPS, 2023)",
        "akretion/nfelib, DPS de exemplo (MIT)", NFELIB + "nfse/samples/v1_0/dps-regime-normal.xml",
        "Pedido de emissão anterior à reforma, só com ISS: o retrato de hoje."),
    EntradaCatalogo(
        "cupom-manual-danfe", "cupom/manual-danfe-nfce-exemplo1-sem-consumidor.png", "NFC-e",
        "Cupom do manual oficial do DANFE NFC-e (foto)",
        "Manual de Padrões Técnicos do DANFE NFC-e e QR Code v4.2 (ENCAT/Sefaz), exemplo 1",
        "https://migrate.info/desenvolvedores/web/BR/InvoiCy/Brasil/Documentos/Manual_DANFE_NFCe_Versao4.2.pdf",
        "Cupom hipotético oficial com 4 itens, desconto e troco, lido pela IA local a partir da imagem.", "foto"),
)


class Exemplo(BaseModel):
    id: str
    tipo: TipoExemplo
    formato: Literal["xml", "foto"]
    titulo: str
    emitente: str | None = None
    uf: str | None = None
    fonte: str
    fonte_url: str | None = None
    destaque: str
    qtd_itens: int | None = None
    total: Decimal | None = None


@lru_cache(maxsize=64)
def _nota_do_xml(caminho: Path, _mtime: float) -> Nota | None:
    try:
        return parse_xml_nota(caminho.read_bytes())
    except (OSError, NotaInvalida):
        return None


def nota_do_exemplo(pasta: Path, e: EntradaCatalogo) -> Nota | None:
    caminho = pasta / e.arquivo
    if e.formato != "xml" or not caminho.exists():
        return None
    return _nota_do_xml(caminho, caminho.stat().st_mtime)


def disponiveis(pasta: Path, com_foto: bool) -> list[EntradaCatalogo]:
    """Só o que existe no disco; foto só quando há IA de verdade (o provedor demo inventaria a nota)."""
    return [e for e in CATALOGO if (pasta / e.arquivo).exists() and (com_foto or e.formato == "xml")]


def listar(pasta: Path, com_foto: bool) -> list[Exemplo]:
    saida = []
    for e in disponiveis(pasta, com_foto):
        nota = nota_do_exemplo(pasta, e)
        if e.formato == "xml" and nota is None:
            continue
        saida.append(Exemplo(
            id=e.id, tipo=e.tipo, formato=e.formato, titulo=e.titulo, fonte=e.fonte, fonte_url=e.fonte_url,
            destaque=e.destaque,
            emitente=nota.emitente.nome if nota else None, uf=nota.uf if nota else None,
            qtd_itens=len(nota.itens) if nota else None, total=nota.total if nota else None,
        ))
    return saida
