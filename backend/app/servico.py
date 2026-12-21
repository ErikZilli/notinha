"""Fluxo comum das leituras: classificar, calcular hoje x 2027 e salvar."""
from datetime import datetime, timezone
from typing import Literal

from fastapi.concurrency import run_in_threadpool

from app.auth import DEMO_EMAIL, DEMO_NOME, hash_senha, novo_token
from app.contexto import Contexto
from app.calculadora.client import CalculadoraIndisponivel
from app.impostos.motor import comparar, premissas_padrao
from app.impostos.por_ncm import ClassificadorPorNcm
from app.classificacao.texto import normalizar
from app.models import Classificacao, Nota, NotaProcessada
from app.visao.demo import notas_conta_demo


def chave_regra(descricao: str) -> str:
    return normalizar(descricao) or descricao.strip().upper()


def aplicar_regras(ctx: Contexto, nota: Nota, usuario_id: int) -> None:
    """Itens com a mesma descrição de um item já corrigido pela pessoa recebem a correção dela."""
    regras = ctx.banco.regras(usuario_id, sorted({chave_regra(i.descricao) for i in nota.itens}))
    for item in nota.itens:
        r = regras.get(chave_regra(item.descricao))
        if r:
            if r.get("ncm") and r.get("c_class_trib"):
                item.classificacao = Classificacao(
                    ncm=r["ncm"], c_class_trib=r["c_class_trib"], cst_ibscbs=r["c_class_trib"][:3], categoria=r.get("categoria"),
                    nome=r.get("nome"), fonte="usuario", confianca=1.0, estimativa=False,
                    motivo="Corrigido por você em outra nota.")
            item.categoria = r.get("categoria") or item.categoria
            item.nome = r.get("nome") or item.nome


async def classificar(ctx: Contexto, nota: Nota, usuario_id: int | None = None) -> None:
    if usuario_id is not None:
        await run_in_threadpool(aplicar_regras, ctx, nota, usuario_id)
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
    ctx: Contexto, nota: Nota, regime: str | None, usuario_id: int | None,
    origem: Literal["usuario", "ficticia", "exemplo_publico"] = "usuario",
) -> NotaProcessada:
    """Com usuario_id salva e devolve com id; sem, só calcula (id None)."""
    await classificar(ctx, nota, usuario_id)
    impostos = await comparar(nota, ctx.calculadora, premissas_padrao(ctx.settings, regime))
    registro = NotaProcessada(
        status="processada", ficticia=origem == "ficticia", origem=origem, nota=nota, impostos=impostos, criado_em=datetime.now(timezone.utc)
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
            await processar(ctx, nota, None, linha["id"], origem="ficticia")
    token = novo_token()
    await run_in_threadpool(banco.criar_sessao, linha["id"], token)
    return linha, token
