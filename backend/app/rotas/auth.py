from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.auth import (
    PedidoCadastro, PedidoLogin, Sessao, Usuario, hash_senha, normalizar_email, novo_token,
    usuario_de, validar_cadastro, verificar_senha,
)
from app.contexto import ErroApi, ctx, token_do_pedido, usuario_atual
from app.servico import garantir_conta_demo

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/cadastro", status_code=201, response_model=Sessao)
async def cadastro(request: Request, pedido: PedidoCadastro) -> Sessao:
    erro = validar_cadastro(pedido)
    if erro:
        raise ErroApi(422, "Cadastro inválido", erro)
    banco = ctx(request).banco
    email = normalizar_email(pedido.email)
    if await run_in_threadpool(banco.usuario_por_email, email) is not None:
        raise ErroApi(409, "E-mail já cadastrado", "Já existe uma conta com esse e-mail. Entre com sua senha.")
    id_ = await run_in_threadpool(banco.criar_usuario, pedido.nome.strip(), email, hash_senha(pedido.senha))
    token = novo_token()
    await run_in_threadpool(banco.criar_sessao, id_, token)
    return Sessao(token=token, usuario=Usuario(id=id_, nome=pedido.nome.strip(), email=email, demo=False))


@router.post("/login", response_model=Sessao)
async def login(request: Request, pedido: PedidoLogin) -> Sessao:
    banco = ctx(request).banco
    linha = await run_in_threadpool(banco.usuario_por_email, normalizar_email(pedido.email))
    ok = await run_in_threadpool(verificar_senha, linha["senha_hash"] if linha else None, pedido.senha)
    if not ok or linha is None or linha["demo"]:
        raise ErroApi(401, "Login inválido", "E-mail ou senha incorretos.")
    token = novo_token()
    await run_in_threadpool(banco.criar_sessao, linha["id"], token)
    return Sessao(token=token, usuario=usuario_de(linha))


@router.post("/demo", response_model=Sessao)
async def demo(request: Request) -> Sessao:
    linha, token = await garantir_conta_demo(ctx(request))
    return Sessao(token=token, usuario=usuario_de(linha))


@router.get("/eu", response_model=Usuario)
def eu(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    return usuario


@router.post("/sair", status_code=204)
def sair(request: Request, _: Usuario = Depends(usuario_atual)) -> Response:
    ctx(request).banco.apagar_sessao(token_do_pedido(request))
    return Response(status_code=204)
