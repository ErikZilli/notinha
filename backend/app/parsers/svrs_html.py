"""Parser do HTML público do QR da NFC-e no SVRS (RS)."""
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from bs4 import BeautifulSoup, Tag

from app.models import Emitente, Item, Nota

_FUSO_RS = timezone(timedelta(hours=-3))


class HtmlNfceInvalido(ValueError):
    """Página não tem os dados da NFC-e (chave inexistente, layout novo, captcha)."""


def _limpo(texto: str | None) -> str:
    return re.sub(r"\s+", " ", texto or "").strip()


def decimal_br(texto: str | None) -> Decimal | None:
    """'1.234,56' -> Decimal('1234.56')."""
    t = re.sub(r"[^\d,.-]", "", texto or "")
    if not t:
        return None
    t = t.replace(".", "").replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def _span_texto(tr: Tag, classe: str) -> str:
    el = tr.find("span", class_=classe)
    if el is None:
        return ""
    strong = el.find("strong")
    if strong is not None:
        strong.extract()
    return _limpo(el.get_text())


def _itens(tabela: Tag) -> list[Item]:
    itens: list[Item] = []
    for n, tr in enumerate(tabela.find_all("tr", id=re.compile(r"^Item")), start=1):
        codigo = re.search(r"C[oó]digo:\s*([^)\s]+)", _limpo(tr.find("span", class_="RCod").get_text()))
        valor = decimal_br(_limpo(tr.find("span", class_="valor").get_text()))
        if valor is None:
            raise HtmlNfceInvalido("item sem valor total")
        itens.append(
            Item(
                numero=n,
                descricao=_limpo(tr.find("span", class_="txtTit").get_text()),
                codigo=codigo.group(1) if codigo else None,
                quantidade=decimal_br(_span_texto(tr, "Rqtd")) or Decimal("1"),
                unidade=_span_texto(tr, "RUN") or "UN",
                valor_unitario=decimal_br(_span_texto(tr, "RvlUnit")),
                valor_total=valor,
            )
        )
    return itens


def _linhas_total(soup: BeautifulSoup) -> dict[str, str]:
    linhas: dict[str, str] = {}
    total = soup.find(id="totalNota")
    if total is None:
        return linhas
    for div in total.find_all("div"):
        label, valor = div.find("label"), div.find("span", class_="totalNumb")
        if label is not None and valor is not None:
            linhas.setdefault(_limpo(label.get_text()), _limpo(valor.get_text()))
    return linhas


def _valor_por_rotulo(linhas: dict[str, str], prefixo: str) -> Decimal | None:
    for rotulo, valor in linhas.items():
        if rotulo.lower().startswith(prefixo.lower()):
            return decimal_br(valor)
    return None


def parse_svrs_html(html: str) -> Nota:
    soup = BeautifulSoup(html, "html.parser")
    tabela = soup.find("table", id="tabResult")
    if tabela is None:
        raise HtmlNfceInvalido("página sem tabela de itens")
    itens = _itens(tabela)
    if not itens:
        raise HtmlNfceInvalido("página sem itens")

    topo = soup.find("div", class_="txtCenter")
    textos = topo.find_all("div", class_="text") if topo else []
    nome = soup.find(id="u20")
    cnpj = re.sub(r"\D", "", textos[0].get_text()) if textos else ""
    endereco = None
    if len(textos) > 1:
        partes = [_limpo(p) for p in textos[1].get_text().split(",")]
        endereco = ", ".join(p for p in partes if p and p != "0") or None

    texto_infos = _limpo(soup.find(id="infos").get_text()) if soup.find(id="infos") else ""
    emissao = re.search(r"Emiss[aã]o:\s*(\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2})", texto_infos)
    data = (
        datetime.strptime(emissao.group(1), "%d/%m/%Y %H:%M:%S").replace(tzinfo=_FUSO_RS)
        if emissao
        else None
    )
    chave_el = soup.find("span", class_="chave")
    chave = re.sub(r"\D", "", chave_el.get_text()) if chave_el else None

    linhas = _linhas_total(soup)
    return Nota(
        origem="qr",
        modelo="65",
        chave=chave if chave and len(chave) == 44 else None,
        uf="RS",
        emitente=Emitente(
            cnpj=cnpj if len(cnpj) == 14 else None,
            nome=_limpo(nome.get_text()) if nome else None,
            uf="RS",
            endereco=endereco,
        ),
        data_emissao=data,
        itens=itens,
        total=_valor_por_rotulo(linhas, "Valor a pagar"),
        desconto=_valor_por_rotulo(linhas, "Descontos"),
        tributos_aproximados=_valor_por_rotulo(linhas, "Informação dos Tributos"),
    )
