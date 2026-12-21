from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.concurrency import run_in_threadpool

from app.auth import Usuario
from app.contexto import ErroApi, ctx, usuario_atual
from app.gastos import FUSO, Gastos, calcular_gastos, intervalo_historico, mes_valido

router = APIRouter(tags=["gastos"])


@router.get("/gastos", response_model=Gastos)
async def gastos(request: Request, mes: str | None = Query(None), usuario: Usuario = Depends(usuario_atual)) -> Gastos:
    agora = datetime.now(FUSO)
    mes = mes or f"{agora.year:04d}-{agora.month:02d}"
    if not mes_valido(mes):
        raise ErroApi(422, "Mês inválido", "Use o formato AAAA-MM, por exemplo 2026-12.")
    inicio, fim = intervalo_historico(mes)
    notas = await run_in_threadpool(ctx(request).banco.notas_do_periodo, usuario.id, inicio, fim)
    return calcular_gastos(notas, mes, agora)
