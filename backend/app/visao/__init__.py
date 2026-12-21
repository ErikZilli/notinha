"""Provedores de visão plugáveis. Nunca gastar sem OK: anthropic só com chave do próprio usuário."""
import httpx

from app.visao.base import OpcaoClassificacao, ProvedorIndisponivel, ProvedorVisao
from app.visao.demo import ProvedorDemo
from pathlib import Path

from app.visao.ncm_busca import IndiceNcm
from app.visao.ollama import ProvedorOllama, ValidadorFiscal


def criar_provedor(
    nome: str,
    *,
    http: httpx.AsyncClient | None = None,
    validador: ValidadorFiscal | None = None,
    ollama_url: str = "http://localhost:11434",
    ollama_modelo: str = "qwen2.5vl:7b",
    indice_ncm: Path | None = None,
) -> ProvedorVisao:
    if nome == "demo":
        return ProvedorDemo()
    if nome == "ollama":
        if http is None or validador is None:
            raise ProvedorIndisponivel("provedor 'ollama' precisa de cliente HTTP e da calculadora")
        indice = IndiceNcm.carregar(indice_ncm) if indice_ncm else None
        return ProvedorOllama(http, validador, base_url=ollama_url, modelo=ollama_modelo, indice=indice)
    if nome == "anthropic":
        raise ProvedorIndisponivel("provedor 'anthropic' ainda não implementado; use 'ollama' ou 'demo'")
    raise ValueError(f"provedor desconhecido: {nome}")


__all__ = ["OpcaoClassificacao", "ProvedorDemo", "ProvedorIndisponivel", "ProvedorOllama", "ProvedorVisao",
           "criar_provedor"]
