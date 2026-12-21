"""App FastAPI do nota-fiscal-ia."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.calculadora.client import CalculadoraClient
from app.config import Settings
from app.db import RepositorioNotas
from app.impostos.motor import REGIMES, Calculadora, comparar, premissas_padrao
from app.models import Nota, NotaProcessada
from app.parsers.nfce_qr import QrInvalido, parse_qr_nfce
from app.parsers.nfe_xml import NotaInvalida, parse_nfe_xml
from app.svrs import ErroSefaz, buscar_nfce_svrs
from app.visao import ProvedorVisao, criar_provedor

TAMANHO_MAXIMO_UPLOAD = 5 * 1024 * 1024


class ErroApi(Exception):
    def __init__(self, status: int, titulo: str, detalhe: str, **extra: Any) -> None:
        self.status, self.titulo, self.detalhe, self.extra = status, titulo, detalhe, extra


class PedidoQr(BaseModel):
    url: str
    regime: str | None = None


def _problema(status: int, titulo: str, detalhe: str, **extra: Any) -> JSONResponse:
    """Erro no formato RFC 7807; o campo `detail` traz a mensagem pt-BR para a tela."""
    corpo = {"type": "about:blank", "title": titulo, "status": status, "detail": detalhe, **extra}
    return JSONResponse(corpo, status_code=status, media_type="application/problem+json")


def _validar_regime(regime: str | None) -> None:
    if regime is not None and regime not in REGIMES:
        raise ErroApi(422, "Regime inválido", f"Regime '{regime}' não existe. Use: {', '.join(sorted(REGIMES))}.")


async def _ler_upload(arquivo: UploadFile) -> bytes:
    conteudo = await arquivo.read(TAMANHO_MAXIMO_UPLOAD + 1)
    if len(conteudo) > TAMANHO_MAXIMO_UPLOAD:
        raise ErroApi(413, "Arquivo grande demais", "O arquivo passa de 5 MB.")
    return conteudo


def create_app(
    settings: Settings | None = None,
    *,
    calculadora: Calculadora | None = None,
    http: httpx.AsyncClient | None = None,
    provedor: ProvedorVisao | None = None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        cliente = http or httpx.AsyncClient()
        app.state.http = cliente
        app.state.calculadora = calculadora or CalculadoraClient(settings.calculadora_url, cliente)
        try:
            yield
        finally:
            if http is None:
                await cliente.aclose()

    app = FastAPI(title="nota-fiscal-ia", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origens,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    repo = RepositorioNotas(settings.db_path)
    prov = provedor or criar_provedor(settings.provedor_visao)

    @app.exception_handler(ErroApi)
    async def _erro_api(request: Request, exc: ErroApi) -> JSONResponse:
        return _problema(exc.status, exc.titulo, exc.detalhe, **exc.extra)

    async def _classificar(nota: Nota) -> None:
        faltam = [i for i in nota.itens if i.classificacao is None and i.ncm is None]
        if faltam:
            for item, cls in zip(faltam, await prov.classificar_itens(faltam), strict=True):
                item.classificacao = cls
        for item in nota.itens:
            if item.categoria is None and item.classificacao is not None:
                item.categoria = item.classificacao.categoria

    async def _processar(request: Request, nota: Nota, regime: str | None, ficticia: bool = False) -> JSONResponse:
        await _classificar(nota)
        impostos = await comparar(nota, request.app.state.calculadora, premissas_padrao(settings, regime))
        registro = NotaProcessada(status="processada", ficticia=ficticia, nota=nota, impostos=impostos)
        id_ = await run_in_threadpool(repo.salvar, registro)
        corpo = registro.model_copy(update={"id": id_}).model_dump(mode="json")
        return JSONResponse(corpo, status_code=201, headers={"Location": f"/notas/{id_}"})

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/notas/xml", status_code=201, response_model=NotaProcessada)
    async def post_xml(request: Request, arquivo: UploadFile = File(...), regime: str | None = Query(None)) -> JSONResponse:
        _validar_regime(regime)
        conteudo = await _ler_upload(arquivo)
        try:
            nota = parse_nfe_xml(conteudo)
        except NotaInvalida as exc:
            raise ErroApi(422, "XML inválido", f"Não consegui ler o XML da nota: {exc}.") from exc
        return await _processar(request, nota, regime)

    @app.post("/notas/qr", status_code=201, response_model=NotaProcessada)
    async def post_qr(request: Request, pedido: PedidoQr) -> JSONResponse:
        _validar_regime(pedido.regime)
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
        try:
            nota = await buscar_nfce_svrs(qr, request.app.state.http)
        except ErroSefaz as exc:
            raise ErroApi(502, "Falha na Sefaz", f"A consulta do SVRS falhou: {exc}.") from exc
        return await _processar(request, nota, pedido.regime)

    @app.post("/notas/foto", status_code=201, response_model=NotaProcessada)
    async def post_foto(request: Request, arquivo: UploadFile = File(...), regime: str | None = Query(None)) -> JSONResponse:
        _validar_regime(regime)
        tipo = arquivo.content_type or ""
        if not tipo.startswith("image/"):
            raise ErroApi(415, "Tipo não suportado", "Envie uma imagem (JPG, PNG ou WEBP).")
        conteudo = await _ler_upload(arquivo)
        try:
            nota = await prov.ler_cupom(conteudo, tipo)
        except ValueError as exc:
            raise ErroApi(422, "Imagem inválida", f"Não consegui ler a imagem: {exc}.") from exc
        return await _processar(request, nota, regime, ficticia=prov.nome == "demo")

    @app.get("/notas/{id_}", response_model=NotaProcessada)
    async def get_nota(request: Request, id_: int, regime: str | None = Query(None)) -> NotaProcessada:
        _validar_regime(regime)
        registro = await run_in_threadpool(repo.obter, id_)
        if registro is None:
            raise ErroApi(404, "Nota não encontrada", f"Não existe nota com id {id_}.")
        if regime is not None and registro.status == "processada":
            impostos = await comparar(registro.nota, request.app.state.calculadora, premissas_padrao(settings, regime))
            registro = registro.model_copy(update={"impostos": impostos})
        return registro

    return app


app = create_app()
