"""Provedores de visão plugáveis. Nunca gastar sem OK: anthropic só com chave do próprio usuário."""
from pathlib import Path

import httpx

from app.classificacao.dicionario import Dicionario
from app.classificacao.escolha import EscolhaTexto
from app.classificacao.pipeline import ClassificadorNcm
from app.classificacao.semantica import Embedder, IndiceSemantico, VizinhosNcm
from app.visao.base import OpcaoClassificacao, ProvedorIndisponivel, ProvedorVisao
from app.visao.demo import ProvedorDemo
from app.visao.ncm_busca import IndiceNcm
from app.visao.ollama import ProvedorOllama, ValidadorFiscal


def criar_classificador(http: httpx.AsyncClient, pasta: Path, ollama_url: str, modelo_texto: str) -> ClassificadorNcm | None:
    """Camadas do NCM; None se os índices (scripts/indexar_semantico.py e montar_exemplos_semanticos.py) faltarem."""
    emb = Embedder(http, ollama_url)
    sem, viz = IndiceSemantico.carregar(pasta, emb), VizinhosNcm.carregar(pasta, emb)
    if sem is None:
        return None
    return ClassificadorNcm(Dicionario.carregar(), sem, EscolhaTexto(http, ollama_url, modelo_texto), vizinhos=viz)


def criar_provedor(
    nome: str,
    *,
    http: httpx.AsyncClient | None = None,
    validador: ValidadorFiscal | None = None,
    ollama_url: str = "http://localhost:11434",
    ollama_modelo: str = "qwen2.5vl:7b",
    ollama_modelo_texto: str = "qwen3:8b",
    indice_ncm: Path | None = None,
) -> ProvedorVisao:
    if nome == "demo":
        return ProvedorDemo()
    if nome == "ollama":
        if http is None or validador is None:
            raise ProvedorIndisponivel("provedor 'ollama' precisa de cliente HTTP e da calculadora")
        indice = IndiceNcm.carregar(indice_ncm) if indice_ncm else None
        classificador = criar_classificador(http, indice_ncm.parent, ollama_url, ollama_modelo_texto) if indice_ncm else None
        return ProvedorOllama(http, validador, base_url=ollama_url, modelo=ollama_modelo, indice=indice,
                              classificador=classificador)
    if nome == "anthropic":
        raise ProvedorIndisponivel("provedor 'anthropic' ainda não implementado; use 'ollama' ou 'demo'")
    raise ValueError(f"provedor desconhecido: {nome}")


__all__ = ["OpcaoClassificacao", "ProvedorDemo", "ProvedorIndisponivel", "ProvedorOllama", "ProvedorVisao",
           "criar_classificador", "criar_provedor"]
