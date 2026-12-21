"""Minha conta: ver, editar nome e e-mail, trocar senha e apagar a conta."""
from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.auth import (
    SENHA_MINIMA, Conta, PedidoConta, PedidoExcluir, PedidoSenha, Sessao, Usuario, email_valido, hash_senha,
    normalizar_email, novo_token, usuario_de, verificar_senha,
)
from app.contexto import ErroApi, ctx, usuario_atual

router = APIRouter(prefix="/conta", tags=["conta"])
SENHA_ERRADA = "A senha atual não confere."


def dono_da_conta(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
    if usuario.demo:
        raise ErroApi(403, "Conta de demonstração",
                      "A conta de demonstração não pode ser alterada. Crie sua conta grátis para editar seus dados.")
    return usuario


async def _conferir_senha(request: Request, usuario_id: int, senha: str | None) -> dict:
    linha = await run_in_threadpool(ctx(request).banco.usuario_por_id, usuario_id)
    if linha is None or not await run_in_threadpool(verificar_senha, linha["senha_hash"], senha or ""):
        raise ErroApi(401, "Senha incorreta", SENHA_ERRADA)
    return linha


def _conta(request: Request, usuario_id: int) -> Conta:
    banco = ctx(request).banco
    linha = banco.usuario_por_id(usuario_id)
    if linha is None:
        raise ErroApi(401, "Sessão inválida", "Sua sessão expirou. Entre de novo.")
    return Conta(**usuario_de(linha).model_dump(), criado_em=linha["criado_em"], total_notas=banco.contar_notas(usuario_id))


@router.get("", response_model=Conta)
def ver(request: Request, usuario: Usuario = Depends(usuario_atual)) -> Conta:
    return _conta(request, usuario.id)


@router.patch("", response_model=Conta)
async def editar(request: Request, pedido: PedidoConta, usuario: Usuario = Depends(dono_da_conta)) -> Conta:
    banco = ctx(request).banco
    nome, email = usuario.nome, usuario.email
    if pedido.nome is not None:
        nome = pedido.nome.strip()
        if not nome:
            raise ErroApi(422, "Dados inválidos", "Informe seu nome.")
        nome = nome[:120]
    if pedido.email is not None and normalizar_email(pedido.email) != usuario.email:
        email = normalizar_email(pedido.email)
        if not email_valido(email):
            raise ErroApi(422, "Dados inválidos", "Informe um e-mail válido.")
        if not pedido.senha_atual:
            raise ErroApi(422, "Dados inválidos", "Para trocar o e-mail, confirme com sua senha atual.")
        await _conferir_senha(request, usuario.id, pedido.senha_atual)
        existente = await run_in_threadpool(banco.usuario_por_email, email)
        if existente is not None:
            raise ErroApi(409, "E-mail já cadastrado", "Esse e-mail já é usado por outra conta.")
    await run_in_threadpool(banco.atualizar_usuario, usuario.id, nome, email)
    return _conta(request, usuario.id)


@router.put("/senha", response_model=Sessao)
async def trocar_senha(request: Request, pedido: PedidoSenha, usuario: Usuario = Depends(dono_da_conta)) -> Sessao:
    await _conferir_senha(request, usuario.id, pedido.senha_atual)
    if len(pedido.senha_nova) < SENHA_MINIMA:
        raise ErroApi(422, "Senha fraca", f"A senha nova precisa ter pelo menos {SENHA_MINIMA} caracteres.")
    token = novo_token()
    await run_in_threadpool(ctx(request).banco.trocar_senha, usuario.id, hash_senha(pedido.senha_nova), token)
    return Sessao(token=token, usuario=usuario)


@router.delete("", status_code=204)
async def apagar(request: Request, pedido: PedidoExcluir, usuario: Usuario = Depends(dono_da_conta)) -> Response:
    await _conferir_senha(request, usuario.id, pedido.senha)
    await run_in_threadpool(ctx(request).banco.apagar_usuario, usuario.id)
    return Response(status_code=204)
