from datetime import datetime

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from decimal import Decimal

from app.auth import Usuario
from app.contexto import ErroApi, ctx, usuario_atual, usuario_que_grava, validar_regime
from app.impostos.motor import comparar, premissas_padrao
from app.models import NotaProcessada
from app.parsers.nfce_qr import QrInvalido, parse_qr_nfce
from app.parsers.nfe_xml import NotaInvalida, parse_nfe_xml
from app.servico import processar
from app.svrs import ErroSefaz, buscar_nfce_svrs
from app.visao.demo import ProvedorDemo

router = APIRouter(prefix="/notas", tags=["notas"])
TAMANHO_MAXIMO_UPLOAD = 5 * 1024 * 1024


class PedidoQr(BaseModel):
    url: str
    regime: str | None = None


class NotaResumo(BaseModel):
    id: int
    loja: str
    data_emissao: datetime | None
    qtd_itens: int
    total: Decimal
    ficticia: bool


def resumo(r: NotaProcessada) -> NotaResumo:
    return NotaResumo(
        id=r.id or 0,
        loja=r.nota.emitente.nome or "Loja",
        data_emissao=r.nota.data_emissao,
        qtd_itens=len(r.nota.itens),
        total=r.nota.total if r.nota.total is not None else sum((i.valor_total for i in r.nota.itens), Decimal("0")),
        ficticia=r.ficticia,
    )


async def ler_upload(arquivo: UploadFile) -> bytes:
    conteudo = await arquivo.read(TAMANHO_MAXIMO_UPLOAD + 1)
    if len(conteudo) > TAMANHO_MAXIMO_UPLOAD:
        raise ErroApi(413, "Arquivo grande demais", "O arquivo passa de 5 MB.")
    return conteudo


def criado(registro: NotaProcessada) -> JSONResponse:
    return JSONResponse(registro.model_dump(mode="json"), status_code=201, headers={"Location": f"/notas/{registro.id}"})


@router.get("", response_model=list[NotaResumo])
async def listar(
    request: Request,
    response: Response,
    limite: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    usuario: Usuario = Depends(usuario_atual),
) -> list[NotaResumo]:
    notas, total = await run_in_threadpool(ctx(request).banco.listar_notas, usuario.id, limite, offset)
    response.headers["X-Total-Count"] = str(total)
    return [resumo(n) for n in notas]


@router.post("/xml", status_code=201, response_model=NotaProcessada)
async def post_xml(
    request: Request, arquivo: UploadFile = File(...), regime: str | None = Query(None),
    usuario: Usuario = Depends(usuario_que_grava),
) -> JSONResponse:
    validar_regime(regime)
    try:
        nota = parse_nfe_xml(await ler_upload(arquivo))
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
    return criado(await processar(c, nota, regime, usuario.id, ficticia=c.provedor.nome == "demo"))


@router.post("/exemplo", response_model=NotaProcessada)
async def post_exemplo(request: Request, usuario: Usuario = Depends(usuario_atual)) -> NotaProcessada:
    """Nota de exemplo do provedor demo. Na conta demo não grava (id null); nas outras, grava."""
    nota = await ProvedorDemo().ler_cupom(b"exemplo", "image/png")
    return await processar(ctx(request), nota, None, None if usuario.demo else usuario.id, ficticia=True)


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
