"""Fluxo comum das leituras: classificar, calcular hoje x 2027 e salvar."""
from datetime import datetime, timezone

from fastapi.concurrency import run_in_threadpool

from app.auth import DEMO_EMAIL, DEMO_NOME, hash_senha, novo_token
from app.contexto import Contexto
from app.calculadora.client import CalculadoraIndisponivel
from app.impostos.motor import comparar, premissas_padrao
from app.impostos.por_ncm import ClassificadorPorNcm
from app.models import Nota, NotaProcessada
from app.visao.demo import notas_conta_demo


async def classificar(ctx: Contexto, nota: Nota) -> None:
    faltam = [i for i in nota.itens if i.classificacao is None and i.ncm is None and i.nbs is None]
    if faltam:
        for item, cls in zip(faltam, await ctx.provedor.classificar_itens(faltam), strict=True):
            item.classificacao = cls
    # NCM na nota, mas sem grupo IBS/CBS (as notas de hoje): cClassTrib pela tabela oficial.
    so_ncm = [i for i in nota.itens if i.ncm and i.ibscbs is None and i.classificacao is None]
    if so_ncm and hasattr(ctx.calculadora, "par_valido"):
        por_ncm = ClassificadorPorNcm(ctx.calculadora)  # type: ignore[arg-type]
        try:
            for item in so_ncm:
                item.classificacao = await por_ncm.classificar(item.ncm, item.cfop)  # type: ignore[arg-type]
        except CalculadoraIndisponivel:
            pass  # sem calculadora, o motor já marca os itens como fora da comparação
    for item in nota.itens:
        if item.classificacao is not None:
            item.categoria = item.categoria or item.classificacao.categoria
            item.nome = item.nome or item.classificacao.nome


async def processar(
    ctx: Contexto, nota: Nota, regime: str | None, usuario_id: int | None, ficticia: bool = False
) -> NotaProcessada:
    """Com usuario_id salva e devolve com id; sem, só calcula (id None)."""
    await classificar(ctx, nota)
    impostos = await comparar(nota, ctx.calculadora, premissas_padrao(ctx.settings, regime))
    registro = NotaProcessada(
        status="processada", ficticia=ficticia, nota=nota, impostos=impostos, criado_em=datetime.now(timezone.utc)
    )
    if usuario_id is None:
        return registro
    id_ = await run_in_threadpool(ctx.banco.salvar_nota, registro, usuario_id)
    return registro.model_copy(update={"id": id_})


async def garantir_conta_demo(ctx: Contexto) -> tuple[dict, str]:
    """Cria a conta demo se faltar e, se as notas dela mudaram, volta ao estado original. Devolve (usuário, token)."""
    banco = ctx.banco
    linha = await run_in_threadpool(banco.usuario_por_email, DEMO_EMAIL)
    if linha is None:
        # Senha aleatória: ninguém entra na demo por /auth/login, só por /auth/demo.
        await run_in_threadpool(banco.criar_usuario, DEMO_NOME, DEMO_EMAIL, hash_senha(novo_token()), True)
        linha = await run_in_threadpool(banco.usuario_por_email, DEMO_EMAIL)
    assert linha is not None
    originais = notas_conta_demo(datetime.now().astimezone())
    if await run_in_threadpool(banco.contar_notas, linha["id"]) != len(originais):
        await run_in_threadpool(banco.apagar_notas_do_usuario, linha["id"])
        for nota in originais:
            await processar(ctx, nota, None, linha["id"], ficticia=True)
    token = novo_token()
    await run_in_threadpool(banco.criar_sessao, linha["id"], token)
    return linha, token
