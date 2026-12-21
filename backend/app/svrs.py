"""Busca da página pública do QR da NFC-e no SVRS. Só RS; outros estados não são acessados."""
import httpx

from app.models import Nota
from app.parsers.nfce_qr import QrNfce
from app.parsers.svrs_html import HtmlNfceInvalido, parse_svrs_html

TAMANHO_MAXIMO = 2_000_000
TIMEOUT = httpx.Timeout(10.0)


class BuscaNaoPermitida(Exception):
    """QR de estado que bloqueia robô (ou sem URL): o servidor não acessa."""


class ErroSefaz(Exception):
    """Falha ao consultar o SVRS ou resposta inesperada."""


async def buscar_nfce_svrs(qr: QrNfce, client: httpx.AsyncClient) -> Nota:
    if not qr.pode_buscar_no_servidor or qr.url is None:
        raise BuscaNaoPermitida(f"busca no servidor só para RS (SVRS); UF da chave: {qr.uf}")
    try:
        resp = await client.get(
            qr.url,
            follow_redirects=False,
            timeout=TIMEOUT,
            headers={"User-Agent": "nota-fiscal-ia/0.1", "Accept": "text/html"},
        )
    except httpx.HTTPError as exc:
        raise ErroSefaz(f"falha de rede: {exc.__class__.__name__}") from exc
    if resp.status_code != 200:
        raise ErroSefaz(f"SVRS respondeu {resp.status_code}")
    if len(resp.content) > TAMANHO_MAXIMO:
        raise ErroSefaz("resposta grande demais")
    try:
        nota = parse_svrs_html(resp.content.decode(resp.encoding or "utf-8", errors="replace"))
    except HtmlNfceInvalido as exc:
        raise ErroSefaz(f"página sem dados da nota: {exc}") from exc
    if nota.chave is None:
        nota.chave = qr.chave
    return nota
