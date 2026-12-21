from fastapi import APIRouter, Query, Request

from app.contexto import ErroApi, ctx
from app.ncm_tabela import LinhaNcm

router = APIRouter(tags=["ncm"])


@router.get("/ncm", response_model=list[LinhaNcm])
def buscar_ncm(request: Request, busca: str = Query(""), limite: int = Query(20, ge=1, le=100)) -> list[LinhaNcm]:
    """Busca na tabela NCM oficial por código (prefixo, com ou sem pontos) ou por texto."""
    if len(busca.strip()) < 2:
        raise ErroApi(422, "Busca curta", "Digite pelo menos 2 caracteres.")
    tabela = ctx(request).tabela_ncm
    if not tabela.disponivel():
        raise ErroApi(503, "Tabela NCM indisponível", "O índice da tabela NCM ainda não foi gerado no servidor.")
    return tabela.buscar(busca.strip(), limite)
