"""Parser local do XML da NF-e / NFC-e (layout 4.00, com grupos IBS/CBS quando houver)."""
from datetime import datetime
from decimal import Decimal, InvalidOperation

from lxml import etree

from app.formato import brl
from app.models import ComposicaoTotal, Emitente, IbsCbs, Item, Nota

# Tabela de cUF (IBGE) para sigla.
UF_POR_CODIGO = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}

_PARSER = etree.XMLParser(
    resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False, remove_comments=True
)


class NotaInvalida(ValueError):
    """O conteúdo não é um XML de NF-e/NFC-e utilizável."""


def _filho(el: etree._Element | None, nome: str) -> etree._Element | None:
    if el is None:
        return None
    for c in el:
        if isinstance(c.tag, str) and etree.QName(c).localname == nome:
            return c
    return None


def _caminho(el: etree._Element | None, *nomes: str) -> etree._Element | None:
    for n in nomes:
        el = _filho(el, n)
    return el


def _busca(el: etree._Element, nome: str) -> etree._Element | None:
    achados = el.xpath(f".//*[local-name()='{nome}']")
    return achados[0] if achados else None


def _texto(el: etree._Element | None, *nomes: str) -> str | None:
    alvo = _caminho(el, *nomes) if nomes else el
    if alvo is None or alvo.text is None:
        return None
    t = alvo.text.strip()
    return t or None


def _dec(el: etree._Element | None, *nomes: str) -> Decimal | None:
    t = _texto(el, *nomes)
    if t is None:
        return None
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def _grupo_unico(el: etree._Element | None) -> etree._Element | None:
    """ICMS/PIS/COFINS têm um subgrupo variável (ICMS00, PISAliq...): devolve o primeiro."""
    if el is None:
        return None
    for c in el:
        if isinstance(c.tag, str):
            return c
    return None


def _ibscbs(imposto: etree._Element | None) -> IbsCbs | None:
    g = _filho(imposto, "IBSCBS")
    if g is None:
        return None
    gi = _filho(g, "gIBSCBS")
    return IbsCbs(
        cst=_texto(g, "CST"),
        c_class_trib=_texto(g, "cClassTrib"),
        v_bc=_dec(gi, "vBC"),
        p_ibs_uf=_dec(gi, "gIBSUF", "pIBSUF"),
        p_ibs_mun=_dec(gi, "gIBSMun", "pIBSMun"),
        p_cbs=_dec(gi, "gCBS", "pCBS"),
        p_red_ibs_uf=_dec(gi, "gIBSUF", "gRed", "pRedAliq"),
        p_red_ibs_mun=_dec(gi, "gIBSMun", "gRed", "pRedAliq"),
        p_red_cbs=_dec(gi, "gCBS", "gRed", "pRedAliq"),
        v_ibs_uf=_dec(gi, "gIBSUF", "vIBSUF"),
        v_ibs_mun=_dec(gi, "gIBSMun", "vIBSMun"),
        v_ibs=_dec(gi, "vIBS"),
        v_cbs=_dec(gi, "gCBS", "vCBS"),
    )


def _item(det: etree._Element) -> Item:
    prod = _filho(det, "prod")
    imposto = _filho(det, "imposto")
    icms = _grupo_unico(_filho(imposto, "ICMS"))
    pis = _grupo_unico(_filho(imposto, "PIS"))
    cofins = _grupo_unico(_filho(imposto, "COFINS"))
    valor_total = _dec(prod, "vProd")
    if valor_total is None:
        raise NotaInvalida("item sem vProd")
    return Item(
        numero=int(det.get("nItem", "0")),
        descricao=_texto(prod, "xProd") or "",
        codigo=_texto(prod, "cProd"),
        quantidade=_dec(prod, "qCom") or Decimal("1"),
        unidade=_texto(prod, "uCom") or "UN",
        valor_unitario=_dec(prod, "vUnCom"),
        valor_total=valor_total,
        ncm=_texto(prod, "NCM"),
        cfop=_texto(prod, "CFOP"),
        cst_icms=_texto(icms, "CST") or _texto(icms, "CSOSN"),
        cst_pis=_texto(pis, "CST"),
        cst_cofins=_texto(cofins, "CST"),
        v_icms=_dec(icms, "vICMS"),
        v_pis=_dec(pis, "vPIS"),
        v_cofins=_dec(cofins, "vCOFINS"),
        ibscbs=_ibscbs(imposto),
    )


_ROTULOS_TOTAL = {"frete": "frete", "seguro": "seguro", "outros": "outras despesas", "ipi": "IPI", "st": "ICMS-ST"}


def _composicao(tot: etree._Element | None) -> ComposicaoTotal | None:
    if tot is None or _dec(tot, "vProd") is None or _dec(tot, "vNF") is None:
        return None
    z = Decimal("0")
    c = ComposicaoTotal(
        produtos=_dec(tot, "vProd") or z, frete=_dec(tot, "vFrete") or z, seguro=_dec(tot, "vSeg") or z,
        outros=_dec(tot, "vOutro") or z, ipi=_dec(tot, "vIPI") or z, st=_dec(tot, "vST") or z,
        desconto=_dec(tot, "vDesc") or z, total=_dec(tot, "vNF") or z,
    )
    c.diferenca = c.total - c.produtos
    if c.diferenca != z:
        partes = [f"{rot} de {brl(getattr(c, campo))}" for campo, rot in _ROTULOS_TOTAL.items() if getattr(c, campo) > z]
        if c.desconto > z:
            partes.append(f"desconto de {brl(c.desconto)}")
        c.explicacao = (f"O total inclui {' e '.join(partes)}, que não está nos itens." if partes
                        else f"O total difere da soma dos itens em {brl(c.diferenca)}.")
    return c


def parse_nfe_xml(conteudo: bytes) -> Nota:
    """Lê nfeProc, NFe, enviNFe ou infNFe e devolve a Nota normalizada."""
    if not conteudo or not conteudo.strip():
        raise NotaInvalida("arquivo vazio")
    try:
        raiz = etree.fromstring(conteudo, parser=_PARSER)
    except etree.XMLSyntaxError as exc:
        raise NotaInvalida("XML malformado") from exc

    inf = raiz if etree.QName(raiz).localname == "infNFe" else _busca(raiz, "infNFe")
    if inf is None:
        raise NotaInvalida("XML sem infNFe")
    ide = _filho(inf, "ide")
    emit = _filho(inf, "emit")
    dets = [c for c in inf if isinstance(c.tag, str) and etree.QName(c).localname == "det"]
    if ide is None or not dets:
        raise NotaInvalida("XML sem ide ou sem itens")

    id_attr = inf.get("Id") or ""
    chave = id_attr[3:] if id_attr.startswith("NFe") else None
    ch_prot = _busca(raiz, "chNFe")
    if ch_prot is not None and ch_prot.text:
        chave = ch_prot.text.strip()

    dh = _texto(ide, "dhEmi")
    modelo = _texto(ide, "mod")
    ender = _filho(emit, "enderEmit")
    return Nota(
        origem="xml",
        modelo=modelo if modelo in ("55", "65") else None,
        chave=chave,
        uf=_texto(ender, "UF") or UF_POR_CODIGO.get(_texto(ide, "cUF") or ""),
        emitente=Emitente(
            cnpj=_texto(emit, "CNPJ"),
            nome=_texto(emit, "xNome"),
            uf=_texto(ender, "UF"),
            municipio_ibge=_texto(ender, "cMun"),
            endereco=", ".join(
                p for p in (_texto(ender, "xLgr"), _texto(ender, "nro"), _texto(ender, "xMun")) if p
            )
            or None,
        ),
        data_emissao=datetime.fromisoformat(dh) if dh else None,
        itens=[_item(d) for d in dets],
        numero=_texto(ide, "nNF"),
        serie=_texto(ide, "serie"),
        total=_dec(inf, "total", "ICMSTot", "vNF"),
        desconto=_dec(inf, "total", "ICMSTot", "vDesc"),
        composicao_total=_composicao(_caminho(inf, "total", "ICMSTot")),
        tributos_aproximados=_dec(inf, "total", "ICMSTot", "vTotTrib"),
    )
