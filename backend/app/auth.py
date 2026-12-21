"""Login simples (projeto de portfólio): senha com argon2id e token de sessão opaco."""
import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from pydantic import BaseModel

DEMO_EMAIL = "demo@notinha.exemplo"
DEMO_NOME = "Conta de demonstração"
SENHA_MINIMA = 8
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ph = PasswordHasher()  # argon2id, parâmetros padrão da lib (RFC 9106, perfil de baixo uso de memória)
_HASH_FALSO = _ph.hash("senha-que-ninguem-usa")


class Usuario(BaseModel):
    id: int
    nome: str
    email: str
    demo: bool


class Sessao(BaseModel):
    token: str
    usuario: Usuario


class PedidoCadastro(BaseModel):
    nome: str
    email: str
    senha: str


class Conta(Usuario):
    criado_em: str
    total_notas: int


class PedidoConta(BaseModel):
    nome: str | None = None
    email: str | None = None
    senha_atual: str | None = None


class PedidoSenha(BaseModel):
    senha_atual: str
    senha_nova: str


class PedidoExcluir(BaseModel):
    senha: str


class PedidoLogin(BaseModel):
    email: str
    senha: str


def normalizar_email(email: str) -> str:
    return email.strip().lower()


def validar_cadastro(p: PedidoCadastro) -> str | None:
    """Devolve a mensagem de erro em pt-BR, ou None se estiver ok."""
    if not p.nome.strip():
        return "Informe seu nome."
    if not _EMAIL.match(normalizar_email(p.email)):
        return "Informe um e-mail válido."
    if len(p.senha) < SENHA_MINIMA:
        return f"A senha precisa ter pelo menos {SENHA_MINIMA} caracteres."
    return None


def email_valido(email: str) -> bool:
    return bool(_EMAIL.match(normalizar_email(email)))


def hash_senha(senha: str) -> str:
    return _ph.hash(senha)


def verificar_senha(hash_: str | None, senha: str) -> bool:
    """Sem usuário, verifica contra um hash falso para o tempo de resposta não denunciar o e-mail."""
    try:
        return _ph.verify(hash_ or _HASH_FALSO, senha) and hash_ is not None
    except (VerificationError, InvalidHashError):
        return False


def novo_token() -> str:
    return secrets.token_urlsafe(32)


def usuario_de(linha: dict) -> Usuario:
    return Usuario(id=linha["id"], nome=linha["nome"], email=linha["email"], demo=bool(linha["demo"]))
