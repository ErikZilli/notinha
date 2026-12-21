"""Escolhe o parser pelo tipo do XML: NFS-e (padrão nacional) ou NF-e/NFC-e."""
from app.models import Nota
from app.parsers.nfe_xml import parse_nfe_xml
from app.parsers.nfse_xml import eh_nfse, parse_nfse_xml


def parse_xml_nota(conteudo: bytes) -> Nota:
    return parse_nfse_xml(conteudo) if eh_nfse(conteudo) else parse_nfe_xml(conteudo)
