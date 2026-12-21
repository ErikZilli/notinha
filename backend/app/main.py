"""App FastAPI do nota-fiscal-ia."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.calculadora.client import CalculadoraClient
from app.config import Settings
from app.contexto import Contexto, ErroApi, problema
from app.db import Banco
from app.impostos.motor import Calculadora
from app.ncm_tabela import TabelaNcm
from app.rotas import auth, conta, exemplos, gastos, ncm, notas
from app.visao import ProvedorVisao, criar_provedor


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
        calc = calculadora or CalculadoraClient(settings.calculadora_url, cliente)
        app.state.ctx = Contexto(
            settings=settings,
            banco=Banco(settings.db_path),
            provedor=provedor or criar_provedor(
                settings.provedor_visao, http=cliente,
                validador=calc if isinstance(calc, CalculadoraClient) else None,
                ollama_url=settings.ollama_url, ollama_modelo=settings.ollama_modelo,
                ollama_modelo_texto=settings.ollama_modelo_texto,
                indice_ncm=settings.indice_ncm,
            ),
            http=cliente,
            calculadora=calc,
            tabela_ncm=TabelaNcm(settings.indice_ncm),
        )
        try:
            yield
        finally:
            if http is None:
                await cliente.aclose()

    app = FastAPI(title="nota-fiscal-ia", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origens,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Total-Count", "Location"],
    )

    @app.exception_handler(ErroApi)
    async def _erro_api(request: Request, exc: ErroApi) -> JSONResponse:
        return problema(exc.status, exc.titulo, exc.detalhe, **exc.extra)

    @app.exception_handler(RequestValidationError)
    async def _erro_validacao(request: Request, exc: RequestValidationError) -> JSONResponse:
        campos = sorted({".".join(str(p) for p in e.get("loc", ())[1:]) or "corpo" for e in exc.errors()})
        return problema(422, "Dados inválidos", f"Confira os dados enviados ({', '.join(campos)}).")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(notas.router)
    app.include_router(gastos.router)
    app.include_router(conta.router)
    app.include_router(exemplos.router)
    app.include_router(ncm.router)
    app.include_router(notas.router_csv)
    return app


app = create_app()
