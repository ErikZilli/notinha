"""Nome e endereço da empresa pelo CNPJ na BrasilAPI (grátis), com cache local e timeout curto."""
from datetime import timedelta
from typing import Any

import httpx
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app.db import Banco

URL_BRASILAPI = "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"
VALIDADE_CACHE = timedelta(days=30)
TIMEOUT = httpx.Timeout(5.0)


class Empresa(BaseModel):
    cnpj: str
    razao_social: str | None = None
    nome_fantasia: str | None = None
    endereco: str | None = None
    municipio: str | None = None
    uf: str | None = None
    municipio_ibge: str | None = None
    situacao: str | None = None
    cnae: str | None = None
    simples: bool | None = None
    regime_tributario: str | None = None

    @property
    def nome(self) -> str | None:
        return self.nome_fantasia or self.razao_social


def _empresa(d: dict[str, Any]) -> Empresa:
    partes = [
        " ".join(p for p in (d.get("descricao_tipo_de_logradouro"), d.get("logradouro")) if p),
        d.get("numero"), d.get("bairro"), d.get("municipio"), d.get("uf"),
    ]
    regimes = sorted(d.get("regime_tributario") or [], key=lambda r: r.get("ano") or 0)
    ibge = d.get("codigo_municipio_ibge")
    return Empresa(
        cnpj=str(d.get("cnpj") or ""),
        razao_social=d.get("razao_social"),
        nome_fantasia=d.get("nome_fantasia") or None,
        endereco=", ".join(str(p) for p in partes if p) or None,
        municipio=d.get("municipio"),
        uf=d.get("uf"),
        municipio_ibge=str(ibge) if ibge else None,
        situacao=d.get("descricao_situacao_cadastral"),
        cnae=d.get("cnae_fiscal_descricao"),
        simples=d.get("opcao_pelo_simples"),
        regime_tributario=regimes[-1].get("forma_de_tributacao") if regimes else None,
    )


async def consultar_cnpj(
    cnpj: str, http: httpx.AsyncClient, banco: Banco, validade: timedelta = VALIDADE_CACHE
) -> Empresa | None:
    """None quando não achar ou a API falhar: quem chama mostra aviso, não erro."""
    em_cache = await run_in_threadpool(banco.cache_cnpj, cnpj, validade)
    if em_cache is not None:
        return _empresa(em_cache)
    try:
        resp = await http.get(URL_BRASILAPI.format(cnpj=cnpj), timeout=TIMEOUT,
                              headers={"User-Agent": "nota-fiscal-ia/0.2"})
    except httpx.HTTPError:
        return None
    if resp.status_code != 200:
        return None
    dados = resp.json()
    dados.pop("qsa", None)  # quadro de sócios tem nome de pessoa: não guardar
    for campo in ("email", "ddd_telefone_1", "ddd_telefone_2", "ddd_fax"):
        dados.pop(campo, None)
    await run_in_threadpool(banco.salvar_cache_cnpj, cnpj, dados)
    return _empresa(dados)
