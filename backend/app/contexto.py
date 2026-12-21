"""Dependências compartilhadas pelas rotas: contexto da app, erros e usuário logado."""
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse

from app.auth import Usuario, usuario_de
from app.config import Settings
from app.db import Banco
from app.ncm_tabela import TabelaNcm
from app.impostos.motor import REGIMES, Calculadora
from app.visao import ProvedorVisao


class ErroApi(Exception):
    def __init__(self, status: int, titulo: str, detalhe: str, **extra: Any) -> None:
        self.status, self.titulo, self.detalhe, self.extra = status, titulo, detalhe, extra


def problema(status: int, titulo: str, detalhe: str, **extra: Any) -> JSONResponse:
    """Erro no formato RFC 7807; `detail` traz a mensagem pt-BR para a tela."""
    corpo = {"type": "about:blank", "title": titulo, "status": status, "detail": detalhe, **extra}
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(corpo, status_code=status, media_type="application/problem+json", headers=headers)


@dataclass
class Contexto:
    settings: Settings
    banco: Banco
    provedor: ProvedorVisao
    http: httpx.AsyncClient
    calculadora: Calculadora
    tabela_ncm: TabelaNcm


def ctx(request: Request) -> Contexto:
    return request.app.state.ctx


def token_do_pedido(request: Request) -> str:
    cabecalho = request.headers.get("Authorization", "")
    tipo, _, token = cabecalho.partition(" ")
    if tipo.lower() != "bearer" or not token.strip():
        raise ErroApi(401, "Não autenticado", "Entre na sua conta para continuar.")
    return token.strip()


def usuario_atual(request: Request) -> Usuario:
    linha = ctx(request).banco.usuario_da_sessao(token_do_pedido(request))
    if linha is None:
        raise ErroApi(401, "Sessão inválida", "Sua sessão expirou. Entre de novo.")
    return usuario_de(linha)


def usuario_que_grava(request: Request) -> Usuario:
    usuario = usuario_atual(request)
    if usuario.demo:
        raise ErroApi(
            403, "Conta de demonstração",
            "A conta de demonstração é só leitura. Crie uma conta grátis para ler suas notas.",
        )
    return usuario


def validar_regime(regime: str | None) -> None:
    if regime is not None and regime not in REGIMES:
        raise ErroApi(422, "Regime inválido", f"Regime '{regime}' não existe. Use: {', '.join(sorted(REGIMES))}.")
