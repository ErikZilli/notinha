from fastapi import APIRouter, Depends, Query, Request
from fastapi.concurrency import run_in_threadpool

from app import exemplos
from app.auth import Usuario
from app.contexto import ErroApi, ctx, usuario_atual, validar_regime
from app.models import NotaProcessada
from app.servico import processar

router = APIRouter(prefix="/exemplos", tags=["exemplos"])


def _com_foto(request: Request) -> bool:
    return ctx(request).settings.provedor_visao != "demo"


@router.get("", response_model=list[exemplos.Exemplo])
async def listar(request: Request, _: Usuario = Depends(usuario_atual)) -> list[exemplos.Exemplo]:
    return await run_in_threadpool(exemplos.listar, ctx(request).settings.exemplos_dir, _com_foto(request))


@router.post("/{id_}/ler", response_model=NotaProcessada)
async def ler(
    request: Request, id_: str, regime: str | None = Query(None), usuario: Usuario = Depends(usuario_atual)
) -> NotaProcessada:
    """Processa o exemplo como se o usuário tivesse enviado. Na conta demo não grava (id null)."""
    validar_regime(regime)
    c = ctx(request)
    pasta = c.settings.exemplos_dir
    entrada = next((e for e in exemplos.disponiveis(pasta, _com_foto(request)) if e.id == id_), None)
    if entrada is None:
        raise ErroApi(404, "Exemplo não encontrado", f"Não existe exemplo '{id_}'.")
    if entrada.formato == "foto":
        try:
            nota = await c.provedor.ler_cupom((pasta / entrada.arquivo).read_bytes(), "image/png")
        except ValueError as exc:
            raise ErroApi(503, "Leitura indisponível", f"Não deu para ler a foto agora: {exc}") from exc
    else:
        nota = exemplos.nota_do_exemplo(pasta, entrada)
        if nota is None:
            raise ErroApi(404, "Exemplo não encontrado", f"O arquivo do exemplo '{id_}' não abriu.")
    nota = nota.model_copy(update={"avisos": [*nota.avisos, f"Exemplo público: {entrada.fonte}."]}, deep=True)
    return await processar(c, nota, regime, None if usuario.demo else usuario.id, origem="exemplo_publico")
