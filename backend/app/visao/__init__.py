"""Provedores de visão plugáveis. Nunca gastar sem OK: anthropic só com chave do próprio usuário."""
from app.visao.base import OpcaoClassificacao, ProvedorIndisponivel, ProvedorVisao
from app.visao.demo import ProvedorDemo

PROVEDORES_PLANEJADOS = frozenset({"ollama", "anthropic"})


def criar_provedor(nome: str, settings: object | None = None) -> ProvedorVisao:
    if nome == "demo":
        return ProvedorDemo()
    if nome in PROVEDORES_PLANEJADOS:
        raise ProvedorIndisponivel(f"provedor '{nome}' ainda não implementado; use 'demo'")
    raise ValueError(f"provedor desconhecido: {nome}")


__all__ = ["OpcaoClassificacao", "ProvedorDemo", "ProvedorIndisponivel", "ProvedorVisao", "criar_provedor"]
