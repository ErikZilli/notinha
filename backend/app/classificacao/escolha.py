"""Camada 3: modelo de TEXTO local escolhe o NCM entre candidatos (lista fechada), com confiança e motivo."""
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

import httpx

MODELO_TEXTO = "qwen3:8b"


@dataclass(frozen=True)
class Pedido:
    numero: int
    descricao: str
    candidatos: Sequence[tuple[str, str]]  # (ncm, texto oficial)
    dica: str = ""


@dataclass(frozen=True)
class Escolha:
    ncm: str
    confianca: float
    motivo: str


class EscolhaTexto:
    def __init__(self, http: httpx.AsyncClient, base_url: str = "http://localhost:11434", modelo: str = MODELO_TEXTO,
                 timeout: float = 300.0) -> None:
        self._http, self._base, self.modelo, self._timeout = http, base_url.rstrip("/"), modelo, timeout

    async def escolher(self, pedidos: Sequence[Pedido]) -> dict[int, Escolha]:
        if not pedidos:
            return {}
        blocos = []
        for p in pedidos:
            opcoes = "\n".join(f"   {ncm}: {texto}" for ncm, texto in p.candidatos)
            dica = f"\n   (pista: {p.dica})" if p.dica else ""
            blocos.append(f"Produto {p.numero}: {p.descricao}{dica}\n{opcoes}")
        prompt = (
            "Você é especialista em classificação fiscal de mercadorias (NCM) no varejo brasileiro. Para cada produto "
            "de nota ou cupom, escolha o NCM SOMENTE entre as opções listadas abaixo dele (textos da tabela oficial). "
            "Interprete abreviações e marcas (ex.: COCA COLA é refrigerante; IOG é iogurte). Considere o que o produto "
            "É, não para que serve. Dê confianca de 0 a 1 e motivo curto em português.\n\n" + "\n\n".join(blocos)
        )
        schema = {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "object", "properties": {
            "numero": {"type": "integer"}, "ncm": {"type": "string"}, "confianca": {"type": "number"},
            "motivo": {"type": "string"}}, "required": ["numero", "ncm", "confianca", "motivo"]}}}, "required": ["itens"]}
        try:
            r = await self._http.post(f"{self._base}/api/chat", timeout=self._timeout, json={
                "model": self.modelo, "stream": False, "think": False, "format": schema,
                "messages": [{"role": "user", "content": prompt}],
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1500},
            })
            r.raise_for_status()
            dados = json.loads(r.json()["message"]["content"])
        except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
            raise ValueError(f"modelo de texto indisponível ou resposta fora do formato ({exc.__class__.__name__})") from exc
        validos = {p.numero: {n for n, _ in p.candidatos} for p in pedidos}
        saida: dict[int, Escolha] = {}
        for it in dados.get("itens") or []:
            if not isinstance(it, dict):
                continue
            num, ncm = int(it.get("numero") or 0), re.sub(r"\D", "", str(it.get("ncm") or ""))
            if ncm in validos.get(num, set()):  # lista fechada
                conf = max(0.0, min(1.0, float(it.get("confianca") or 0)))
                saida[num] = Escolha(ncm, conf, str(it.get("motivo") or "")[:200])
        return saida
