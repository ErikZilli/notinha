import csv
import io
import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.auth import Usuario
from app.contexto import ErroApi, ctx, usuario_atual, usuario_que_grava, validar_regime
from app.calculadora.client import CalculadoraIndisponivel
from app.impostos.motor import comparar, premissas_padrao
from app.impostos.por_ncm import DATA_TABELAS, PADRAO, ClassificadorPorNcm, ncm_compativel
from app.cnpj import consultar_cnpj
from app.models import Categoria, Classificacao, Emitente, Nota, NotaProcessada
from app.parsers.chave import ChaveInvalida, decodificar_chave
from app.parsers.nfce_qr import QrInvalido, parse_qr_nfce
from app.parsers.nfe_xml import NotaInvalida
from app.parsers.xml_nota import parse_xml_nota
from app.gastos import FUSO
from app.servico import chave_regra, processar
from app.svrs import ErroSefaz, buscar_nfce_svrs
from app.visao.demo import ProvedorDemo

router = APIRouter(prefix="/notas", tags=["notas"])
router_csv = APIRouter(tags=["notas"])
TAMANHO_MAXIMO_UPLOAD = 5 * 1024 * 1024


class PedidoQr(BaseModel):
    url: str
    regime: str | None = None


class PedidoChave(BaseModel):
    chave: str
    regime: str | None = None


REGIME_POR_CNPJ = {"LUCRO REAL": "lucro_real", "LUCRO PRESUMIDO": "lucro_presumido"}


class NotaResumo(BaseModel):
    id: int
    loja: str
    data_emissao: datetime | None
    qtd_itens: int
    total: Decimal
    ficticia: bool
    origem: str = "usuario"


def resumo(r: NotaProcessada) -> NotaResumo:
    return NotaResumo(
        id=r.id or 0,
        loja=r.nota.emitente.nome or "Loja",
        data_emissao=r.nota.data_emissao,
        qtd_itens=len(r.nota.itens),
        total=r.nota.total if r.nota.total is not None else sum((i.valor_total for i in r.nota.itens), Decimal("0")),
        ficticia=r.ficticia,
        origem=r.origem,
    )


async def ler_upload(arquivo: UploadFile) -> bytes:
    conteudo = await arquivo.read(TAMANHO_MAXIMO_UPLOAD + 1)
    if len(conteudo) > TAMANHO_MAXIMO_UPLOAD:
        raise ErroApi(413, "Arquivo grande demais", "O arquivo passa de 5 MB.")
    return conteudo


def criado(registro: NotaProcessada) -> JSONResponse:
    return JSONResponse(registro.model_dump(mode="json"), status_code=201, headers={"Location": f"/notas/{registro.id}"})


def intervalo_datas(de: str | None, ate: str | None) -> tuple[datetime | None, datetime | None]:
    """'AAAA-MM-DD' nos dois lados, inclusivos, no fuso de São Paulo."""
    def dia(texto: str | None, nome: str) -> date | None:
        if texto is None or texto == "":
            return None
        try:
            return date.fromisoformat(texto)
        except ValueError as exc:
            raise ErroApi(422, "Data inválida", f"'{nome}' deve vir como AAAA-MM-DD.") from exc

    d, a = dia(de, "de"), dia(ate, "ate")
    if d and a and d > a:
        raise ErroApi(422, "Período inválido", "A data inicial é depois da final.")
    inicio = datetime.combine(d, time.min, FUSO) if d else None
    fim = datetime.combine(a + timedelta(days=1), time.min, FUSO) if a else None
    return inicio, fim


@router.get("", response_model=list[NotaResumo])
async def listar(
    request: Request,
    response: Response,
    limite: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    busca: str | None = Query(None, max_length=100),
    de: str | None = Query(None),
    ate: str | None = Query(None),
    usuario: Usuario = Depends(usuario_atual),
) -> list[NotaResumo]:
    inicio, fim = intervalo_datas(de, ate)
    notas, total = await run_in_threadpool(ctx(request).banco.listar_notas, usuario.id, limite, offset, busca, inicio, fim)
    response.headers["X-Total-Count"] = str(total)
    return [resumo(n) for n in notas]


@router.post("/xml", status_code=201, response_model=NotaProcessada)
async def post_xml(
    request: Request, arquivo: UploadFile = File(...), regime: str | None = Query(None),
    usuario: Usuario = Depends(usuario_que_grava),
) -> JSONResponse:
    validar_regime(regime)
    try:
        nota = parse_xml_nota(await ler_upload(arquivo))
    except NotaInvalida as exc:
        raise ErroApi(422, "XML inválido", f"Não consegui ler o XML da nota: {exc}.") from exc
    return criado(await processar(ctx(request), nota, regime, usuario.id))


@router.post("/qr", status_code=201, response_model=NotaProcessada)
async def post_qr(request: Request, pedido: PedidoQr, usuario: Usuario = Depends(usuario_que_grava)) -> JSONResponse:
    validar_regime(pedido.regime)
    try:
        qr = parse_qr_nfce(pedido.url)
    except QrInvalido as exc:
        raise ErroApi(422, "QR inválido", f"Não achei uma chave de NFC-e válida: {exc}.") from exc
    if not qr.pode_buscar_no_servidor:
        raise ErroApi(
            422, "Estado sem consulta automática",
            f"Só dá para buscar automático notas do RS (SVRS). Esta é de {qr.uf or 'UF desconhecida'}: "
            "envie a foto do cupom ou o XML.",
            chave=qr.chave, uf=qr.uf,
        )
    c = ctx(request)
    try:
        nota = await buscar_nfce_svrs(qr, c.http)
    except ErroSefaz as exc:
        raise ErroApi(502, "Falha na Sefaz", f"A consulta do SVRS falhou: {exc}.") from exc
    return criado(await processar(c, nota, pedido.regime, usuario.id))


@router.post("/foto", status_code=201, response_model=NotaProcessada)
async def post_foto(
    request: Request, arquivo: UploadFile = File(...), regime: str | None = Query(None),
    usuario: Usuario = Depends(usuario_que_grava),
) -> JSONResponse:
    validar_regime(regime)
    tipo = arquivo.content_type or ""
    if not tipo.startswith("image/"):
        raise ErroApi(415, "Tipo não suportado", "Envie uma imagem (JPG, PNG ou WEBP).")
    c = ctx(request)
    conteudo = await ler_upload(arquivo)
    try:
        nota = await c.provedor.ler_cupom(conteudo, tipo)
    except ValueError as exc:
        raise ErroApi(422, "Imagem inválida", f"Não consegui ler a imagem: {exc}.") from exc
    return criado(await processar(c, nota, regime, usuario.id, origem="ficticia" if c.provedor.nome == "demo" else "usuario"))


@router.post("/chave", status_code=201, response_model=NotaProcessada)
async def post_chave(request: Request, pedido: PedidoChave, usuario: Usuario = Depends(usuario_atual)) -> JSONResponse:
    """Decodifica a chave, busca a empresa pelo CNPJ e, se for NFC-e do RS, completa pelo SVRS.

    Completa: 201 e grava (na conta demo não grava). Parcial: 200, sem gravar, com o que a chave revela.
    """
    validar_regime(pedido.regime)
    try:
        info = decodificar_chave(pedido.chave)
    except ChaveInvalida as exc:
        raise ErroApi(422, "Chave inválida", f"Chave de acesso inválida: {exc}.") from exc
    c = ctx(request)
    empresa = await consultar_cnpj(info.cnpj, c.http, c.banco)
    regime = pedido.regime or REGIME_POR_CNPJ.get((empresa.regime_tributario or "").upper() if empresa else "")
    avisos = [] if empresa else ["Não consegui buscar a empresa pelo CNPJ agora (BrasilAPI)."]

    if info.modelo == "65" and info.uf == "RS":
        qr = parse_qr_nfce(f"https://dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p={info.chave}|3|1")
        try:
            nota = await buscar_nfce_svrs(qr, c.http)
        except ErroSefaz as exc:
            avisos.append(f"A consulta do SVRS falhou ({exc}).")
        else:
            nota.numero, nota.serie = info.numero, info.serie
            nota.avisos.extend(avisos)
            if empresa:
                nota.emitente.municipio_ibge = nota.emitente.municipio_ibge or empresa.municipio_ibge
                nota.emitente.regime_tributario = empresa.regime_tributario
            registro = await processar(c, nota, regime, None if usuario.demo else usuario.id)
            registro = registro.model_copy(update={"chave_info": info})
            corpo = registro.model_dump(mode="json")
            if registro.id is None:
                return JSONResponse(corpo, status_code=200)
            return JSONResponse(corpo, status_code=201, headers={"Location": f"/notas/{registro.id}"})

    avisos.append(
        f"A chave mostra uma {info.tipo_documento} de {info.uf or info.codigo_uf} emitida em "
        f"{info.ano_mes[5:]}/{info.ano_mes[:4]}. Os itens só aparecem com a foto do cupom ou o XML: envie um dos dois."
    )
    nota = Nota(
        origem="chave", modelo=info.modelo if info.modelo in ("55", "65") else None, chave=info.chave,
        uf=info.uf, numero=info.numero, serie=info.serie, avisos=avisos,
        emitente=Emitente(
            cnpj=info.cnpj, nome=empresa.nome if empresa else None, uf=empresa.uf if empresa else info.uf,
            municipio_ibge=empresa.municipio_ibge if empresa else None,
            endereco=empresa.endereco if empresa else None,
            regime_tributario=empresa.regime_tributario if empresa else None,
        ),
    )
    parcial = NotaProcessada(status="parcial", nota=nota, chave_info=info)
    return JSONResponse(parcial.model_dump(mode="json"), status_code=200)


@router.post("/exemplo", response_model=NotaProcessada)
async def post_exemplo(
    request: Request, regime: str | None = Query(None), _: Usuario = Depends(usuario_atual)
) -> NotaProcessada:
    """Nota de exemplo do provedor demo. Nunca grava (id null): quem quer guardar usa /exemplos/{id}/ler."""
    validar_regime(regime)
    nota = await ProvedorDemo().ler_cupom(b"exemplo", "image/png")
    return await processar(ctx(request), nota, regime, None, origem="ficticia")


@router.get("/{id_}", response_model=NotaProcessada)
async def get_nota(
    request: Request, id_: int, regime: str | None = Query(None), usuario: Usuario = Depends(usuario_atual)
) -> NotaProcessada:
    validar_regime(regime)
    c = ctx(request)
    registro = await run_in_threadpool(c.banco.obter_nota, id_, usuario.id)
    if registro is None:
        raise ErroApi(404, "Nota não encontrada", f"Não existe nota com id {id_} na sua conta.")
    if regime is not None and registro.status == "processada":
        impostos = await comparar(registro.nota, c.calculadora, premissas_padrao(c.settings, regime))
        registro = registro.model_copy(update={"impostos": impostos})
    return registro


@router.delete("/{id_}", status_code=204)
async def apagar_nota(request: Request, id_: int, usuario: Usuario = Depends(usuario_que_grava)) -> Response:
    if not await run_in_threadpool(ctx(request).banco.apagar_nota, id_, usuario.id):
        raise ErroApi(404, "Nota não encontrada", f"Não existe nota com id {id_} na sua conta.")
    return Response(status_code=204)


class PedidoCorrecao(BaseModel):
    ncm: str | None = None
    c_class_trib: str | None = None
    categoria: Categoria | None = None
    nome: str | None = None


@router.patch("/{id_}/itens/{numero}", response_model=NotaProcessada)
async def corrigir_item(
    request: Request, id_: int, numero: int, pedido: PedidoCorrecao, usuario: Usuario = Depends(usuario_que_grava)
) -> NotaProcessada:
    """Correção manual de um item. Vale para esta nota e vira regra da conta para a mesma descrição."""
    c = ctx(request)
    if not any(v is not None for v in pedido.model_dump().values()):
        raise ErroApi(422, "Nada para corrigir", "Informe ncm, c_class_trib, categoria ou nome.")
    registro = await run_in_threadpool(c.banco.obter_nota, id_, usuario.id)
    if registro is None:
        raise ErroApi(404, "Nota não encontrada", f"Não existe nota com id {id_} na sua conta.")
    item = next((i for i in registro.nota.itens if i.numero == numero), None)
    if item is None:
        raise ErroApi(404, "Item não encontrado", f"A nota não tem item {numero}.")
    calc = c.calculadora
    ncm = re.sub(r"\D", "", pedido.ncm) if pedido.ncm is not None else (item.classificacao.ncm if item.classificacao else item.ncm)
    cct = pedido.c_class_trib
    if pedido.ncm is not None or cct is not None:
        if not ncm or len(ncm) != 8:
            raise ErroApi(422, "NCM inválido", "O NCM tem 8 dígitos.")
        try:
            if hasattr(calc, "ncm_existe") and not await calc.ncm_existe(ncm, DATA_TABELAS):
                raise ErroApi(422, "NCM inválido", f"O NCM {ncm} não existe na tabela oficial.")
            if cct is None:
                cct = (await ClassificadorPorNcm(calc).classificar(ncm, item.cfop)).c_class_trib if hasattr(calc, "par_valido") else PADRAO
            elif not ncm_compativel(cct, ncm) or (hasattr(calc, "par_valido") and not await calc.par_valido(ncm, cct, DATA_TABELAS)):
                raise ErroApi(422, "Classificação inválida", f"A cClassTrib {cct} não vale para o NCM {ncm} na tabela oficial.")
        except CalculadoraIndisponivel as exc:
            raise ErroApi(503, "Calculadora indisponível", "Não deu para conferir na tabela oficial agora.") from exc
    if pedido.nome is not None:
        item.nome = pedido.nome.strip()[:80] or item.nome
    if pedido.categoria is not None:
        item.categoria = pedido.categoria
    if ncm and cct:
        item.classificacao = Classificacao(ncm=ncm, c_class_trib=cct, cst_ibscbs=cct[:3], categoria=item.categoria,
                                           nome=item.nome, fonte="usuario", confianca=1.0, estimativa=False,
                                           motivo="Corrigido por você.")
    regime = registro.impostos.premissas.regime if registro.impostos else None
    impostos = await comparar(registro.nota, calc, premissas_padrao(c.settings, regime))
    registro = registro.model_copy(update={"impostos": impostos})
    await run_in_threadpool(c.banco.atualizar_nota, id_, usuario.id, registro)
    regra = {"ncm": ncm if cct else None, "c_class_trib": cct, "categoria": item.categoria, "nome": item.nome}
    await run_in_threadpool(c.banco.salvar_regra, usuario.id, chave_regra(item.descricao), regra)
    return registro.model_copy(update={"id": id_})


CABECALHO_CSV = ["data", "loja", "cnpj", "numero", "item", "nome", "categoria", "ncm", "quantidade", "unidade",
                 "valor_unitario", "valor_total", "imposto_hoje", "imposto_2027"]
MAX_CSV = 5000


def _txt(v: str | None) -> str:
    """Texto que começa com = + - @ vira fórmula no Excel: prefixa apóstrofo."""
    v = v or ""
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _br(v: Decimal | None) -> str:
    return "" if v is None else str(v).replace(".", ",")


@router_csv.get("/notas.csv")
async def exportar_csv(
    request: Request, busca: str | None = Query(None, max_length=100), de: str | None = Query(None),
    ate: str | None = Query(None), usuario: Usuario = Depends(usuario_atual),
) -> Response:
    """Uma linha por item; ';' e decimal com vírgula, UTF-8 com BOM para o Excel brasileiro."""
    inicio, fim = intervalo_datas(de, ate)
    notas, _ = await run_in_threadpool(ctx(request).banco.listar_notas, usuario.id, MAX_CSV, 0, busca, inicio, fim)
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    w.writerow(CABECALHO_CSV)
    for reg in reversed(notas):  # mais antiga primeiro
        n = reg.nota
        impostos = {i.numero: i for i in (reg.impostos.itens if reg.impostos else [])}
        data = n.data_emissao.astimezone(FUSO).strftime("%d/%m/%Y") if n.data_emissao else ""
        for it in n.itens:
            imp = impostos.get(it.numero)
            ncm = it.classificacao.ncm if it.classificacao else it.ncm
            w.writerow([data, _txt(n.emitente.nome), n.emitente.cnpj or "", _txt(n.numero), _txt(it.descricao), _txt(it.nome),
                        it.categoria or "", ncm or "", _br(it.quantidade), it.unidade or "", _br(it.valor_unitario),
                        _br(it.valor_total), _br(imp.hoje if imp else None), _br(imp.ano_2027 if imp else None)])
    return Response(content="\ufeff" + saida.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="notinha-notas.csv"'})
