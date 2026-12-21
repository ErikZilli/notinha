"""Parser do XML da NFS-e do padrão nacional (Ambiente Nacional, leiaute 1.01, com grupo IBSCBS opcional).

Fonte do leiaute: XSD tiposComplexos_v1.01.xsd publicado pela Receita Federal no repositório
ReceitaFederal/calculadora-rtc-regime-regular (src/main/resources/xml/nfse/originais).
"""
from datetime import datetime

from lxml import etree

from app.models import DadosServico, Emitente, IbsCbs, Item, Nota, Retencoes
from app.parsers.nfe_xml import _PARSER, UF_POR_CODIGO, NotaInvalida, _busca, _caminho, _dec, _filho, _texto

NS_NFSE = "http://www.sped.fazenda.gov.br/nfse"
# tpRetISSQN: 1 = não retido; 2 = retido pelo tomador; 3 = retido pelo intermediário.
ISS_NAO_RETIDO = "1"


def _raiz(conteudo: bytes) -> etree._Element:
    if not conteudo or not conteudo.strip():
        raise NotaInvalida("arquivo vazio")
    try:
        return etree.fromstring(conteudo, parser=_PARSER)
    except etree.XMLSyntaxError as exc:
        raise NotaInvalida("XML malformado") from exc


def eh_nfse(conteudo: bytes) -> bool:
    try:
        raiz = _raiz(conteudo)
    except NotaInvalida:
        return False
    return etree.QName(raiz).namespace == NS_NFSE


def parse_nfse_xml(conteudo: bytes) -> Nota:
    raiz = _raiz(conteudo)
    inf = raiz if etree.QName(raiz).localname == "infNFSe" else _busca(raiz, "infNFSe")
    dps = _busca(inf if inf is not None else raiz, "infDPS")
    if dps is None:
        raise NotaInvalida("XML sem infNFSe nem infDPS")
    so_dps = inf is None  # DPS: o pedido de emissão, ainda sem número de NFS-e nem valores apurados
    if so_dps:
        inf = dps
    emit, ender = _filho(inf, "emit"), _caminho(inf, "emit", "enderNac")
    if so_dps:
        emit, ender = _filho(dps, "prest"), _caminho(dps, "prest", "end", "endNac")
    val_nfse = None if so_dps else _filho(inf, "valores")
    serv = _caminho(dps, "serv", "cServ")
    valores_dps = _filho(dps, "valores")
    trib = _filho(valores_dps, "trib")
    trib_mun, trib_fed = _filho(trib, "tribMun"), _filho(trib, "tribFed")
    piscofins = _filho(trib_fed, "piscofins")
    toma = _filho(dps, "toma")

    doc_toma = None
    if _texto(toma, "CNPJ"):
        doc_toma = _texto(toma, "CNPJ")
    elif _texto(toma, "CPF"):
        doc_toma = "CPF oculto"
    elif _texto(toma, "NIF"):
        doc_toma = "Exterior (NIF)"

    v_serv = _dec(valores_dps, "vServPrest", "vServ")
    if v_serv is None:
        raise NotaInvalida("NFS-e sem valor do serviço")
    g_ibscbs = _caminho(dps, "IBSCBS", "valores", "trib", "gIBSCBS")
    ibscbs = IbsCbs(cst=_texto(g_ibscbs, "CST"), c_class_trib=_texto(g_ibscbs, "cClassTrib")) if g_ibscbs is not None else None
    v_pis, v_cofins = _dec(piscofins, "vPis"), _dec(piscofins, "vCofins")
    retem_pis_cofins = _texto(piscofins, "tpRetPisCofins") in ("1", "3", "4", "5", "6", "7", "8", "9")
    nbs = _texto(serv, "cNBS")
    tot = _caminho(inf, "IBSCBS", "totCIBS")

    id_attr = inf.get("Id") or ""
    dh = _texto(dps, "dhEmi")
    op_simples = _texto(dps, "prest", "regTrib", "opSimpNac")
    item = Item(
        numero=1,
        descricao=_texto(inf, "xTribNac") or _texto(serv, "xDescServ") or "Serviço",
        nome=_texto(serv, "xDescServ"),
        valor_total=v_serv,
        valor_unitario=v_serv,
        nbs=nbs,
        v_pis=v_pis,
        v_cofins=v_cofins,
        ibscbs=ibscbs,
    )
    uf = _texto(ender, "UF") or UF_POR_CODIGO.get((_texto(dps, "cLocEmi") or "")[:2])
    avisos = ["O ISS continua igual em 2027 (só começa a cair em 2029); a reforma troca PIS/Cofins pela CBS."]
    if so_dps:
        avisos.append("Este XML é uma DPS (pedido de emissão): número da NFS-e e valor do ISS só saem na nota emitida.")
    return Nota(
        origem="xml",
        modelo="nfse",
        chave=id_attr[3:] if id_attr.startswith("NFS") else None,
        numero=_texto(inf, "nNFSe"),
        serie=_texto(dps, "serie"),
        uf=uf,
        emitente=Emitente(
            cnpj=_texto(emit, "CNPJ"), nome=_texto(emit, "xNome"), uf=uf,
            municipio_ibge=_texto(ender, "cMun") or _texto(dps, "cLocEmi"),
            endereco=", ".join(p for p in (_texto(ender, "xLgr"), _texto(ender, "nro"), _texto(ender, "xBairro"),
                                           _texto(inf, "xLocEmi")) if p) or None,
        ),
        data_emissao=datetime.fromisoformat(dh) if dh else None,
        itens=[item],
        total=v_serv,
        servico=DadosServico(
            codigo_tributacao_nacional=_texto(serv, "cTribNac"),
            descricao_tributacao=_texto(inf, "xTribNac"),
            nbs=nbs,
            descricao_nbs=_texto(inf, "xNBS"),
            municipio_incidencia=_texto(inf, "xLocIncid"),
            competencia=_texto(dps, "dCompet"),
            simples_nacional=None if op_simples is None else op_simples != "1",
            tomador_nome=_texto(toma, "xNome"),
            tomador_documento=doc_toma,
            iss_base=_dec(val_nfse, "vBC"),
            iss_aliquota=_dec(val_nfse, "pAliqAplic"),
            iss_valor=_dec(val_nfse, "vISSQN"),
            iss_retido=None if trib_mun is None else _texto(trib_mun, "tpRetISSQN") != ISS_NAO_RETIDO,
            retencoes=Retencoes(
                irrf=_dec(trib_fed, "vRetIRRF"), csll=_dec(trib_fed, "vRetCSLL"), cp=_dec(trib_fed, "vRetCP"),
                pis=v_pis if retem_pis_cofins else None, cofins=v_cofins if retem_pis_cofins else None,
                total=_dec(val_nfse, "vTotalRet"),
            ),
            valor_liquido=_dec(val_nfse, "vLiq"),
            cbs_informada=_dec(tot, "gCBS", "vCBS"),
            ibs_informado=_dec(tot, "gIBS", "vIBSTot"),
        ),
        avisos=avisos,
    )
