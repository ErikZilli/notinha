"""Provedor de visão local e gratuito via Ollama (padrão: qwen2.5vl:7b, cabe em 8 GB de VRAM)."""
import base64
import json
import re
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

import httpx

from app.calculadora.client import CalculadoraIndisponivel
from app.models import Classificacao, Emitente, Item, Nota
from app.visao.base import OpcaoClassificacao

MODELO_PADRAO = "qwen2.5vl:7b"
URL_PADRAO = "http://localhost:11434"
DATA_TABELAS = "2027-03-10"
FUSO = timezone(timedelta(hours=-3))
CATEGORIAS = ["alimentos", "bebidas", "limpeza", "higiene", "hortifruti", "padaria", "outros"]
# LISTA FECHADA de cClassTrib de varejo de bens (tabela oficial da calculadora). A IA só pode escolher destes.
LISTA_FECHADA = ["000001", "200003", "200004", "200009", "200013", "200014", "200030", "200032", "200034", "200035"]
PADRAO = "000001"

_SCHEMA_CUPOM: dict[str, Any] = {
    "type": "object",
    "properties": {
        "loja": {"type": "string"},
        "cnpj": {"type": "string"},
        "data_emissao": {"type": "string", "description": "DD/MM/AAAA HH:MM:SS"},
        "total": {"type": "number"},
        "itens": {"type": "array", "items": {"type": "object", "properties": {
            "descricao": {"type": "string"}, "quantidade": {"type": "number"}, "unidade": {"type": "string"},
            "valor_unitario": {"type": "number"}, "valor_total": {"type": "number"},
        }, "required": ["descricao", "quantidade", "unidade", "valor_total"]}},
    },
    "required": ["loja", "cnpj", "data_emissao", "total", "itens"],
}
_PROMPT_CUPOM = (
    "Leia este cupom fiscal brasileiro (NFC-e) e devolva JSON com: loja (razão social), cnpj, "
    "data_emissao (DD/MM/AAAA HH:MM:SS), total (valor total) e itens, na ordem, com descricao exatamente como "
    "impressa, quantidade, unidade, valor_unitario e valor_total. Números com ponto decimal. "
    "Ignore CPF do consumidor se houver."
)


class ValidadorFiscal(Protocol):
    async def ncm_existe(self, ncm: str, data: str) -> bool: ...
    async def par_valido(self, ncm: str, c_class_trib: str, data: str) -> bool: ...
    async def classificacoes(self, data: str) -> dict[str, str]: ...


def _dec(v: Any) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v).replace(",", ".")) if not isinstance(v, (int, float)) else Decimal(str(v))
    except InvalidOperation:
        return None


def _data(texto: str | None) -> datetime | None:
    if not texto:
        return None
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto.strip(), fmt).replace(tzinfo=FUSO)
        except ValueError:
            continue
    return None


class ProvedorOllama:
    nome = "ollama"

    def __init__(
        self, http: httpx.AsyncClient, validador: ValidadorFiscal,
        base_url: str = URL_PADRAO, modelo: str = MODELO_PADRAO, timeout: float = 300.0,
    ) -> None:
        self._http, self._validador = http, validador
        self._base, self.modelo, self._timeout = base_url.rstrip("/"), modelo, timeout
        self._descricoes: dict[str, str] | None = None

    async def _chat(self, conteudo: str, schema: dict[str, Any], imagem: bytes | None = None) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": "user", "content": conteudo}
        if imagem is not None:
            msg["images"] = [base64.b64encode(imagem).decode()]
        try:
            resp = await self._http.post(self._base + "/api/chat", timeout=self._timeout, json={
                "model": self.modelo, "stream": False, "format": schema, "messages": [msg],
                "options": {"temperature": 0},
            })
        except httpx.HTTPError as exc:
            raise ValueError(f"Ollama indisponível ({exc.__class__.__name__}); rode 'ollama serve'") from exc
        if resp.status_code != 200:
            raise ValueError(f"Ollama respondeu {resp.status_code}")
        try:
            dados = json.loads(resp.json()["message"]["content"])
        except (KeyError, json.JSONDecodeError) as exc:
            raise ValueError("resposta do modelo fora do formato esperado") from exc
        if not isinstance(dados, dict):
            raise ValueError("resposta do modelo fora do formato esperado")
        return dados

    async def ler_cupom(self, imagem: bytes, tipo_mime: str) -> Nota:
        if not imagem:
            raise ValueError("imagem vazia")
        d = await self._chat(_PROMPT_CUPOM, _SCHEMA_CUPOM, imagem)
        itens: list[Item] = []
        for n, it in enumerate(d.get("itens") or [], start=1):
            vt, qtd = _dec(it.get("valor_total")), _dec(it.get("quantidade")) or Decimal("1")
            if vt is None or not str(it.get("descricao") or "").strip():
                continue
            vu = _dec(it.get("valor_unitario")) or (vt / qtd).quantize(Decimal("0.01"))
            itens.append(Item(numero=n, descricao=str(it["descricao"]).strip().upper(), quantidade=qtd,
                              unidade=str(it.get("unidade") or "UN").strip().upper(), valor_unitario=vu,
                              valor_total=vt.quantize(Decimal("0.01"))))
        total = _dec(d.get("total"))
        avisos = [f"Lido por IA local ({self.modelo}): confira os valores."]
        soma = sum((i.valor_total for i in itens), Decimal("0"))
        if total is not None and abs(soma - total) > Decimal("0.05"):
            avisos.append(f"A soma dos itens (R$ {soma}) não bate com o total lido (R$ {total}): confira a foto.")
        cnpj = re.sub(r"\D", "", str(d.get("cnpj") or ""))
        return Nota(
            origem="foto", modelo="65",
            emitente=Emitente(nome=str(d.get("loja") or "").strip() or None, cnpj=cnpj if len(cnpj) == 14 else None),
            data_emissao=_data(d.get("data_emissao")),
            itens=itens, total=total.quantize(Decimal("0.01")) if total is not None else None, avisos=avisos,
        )

    async def _lista(self) -> dict[str, str]:
        if self._descricoes is None:
            try:
                todas = await self._validador.classificacoes(DATA_TABELAS)
            except CalculadoraIndisponivel:
                todas = {}
            self._descricoes = {c: todas.get(c, "") for c in LISTA_FECHADA}
        return self._descricoes

    async def classificar_itens(
        self, itens: Sequence[Item], opcoes: Sequence[OpcaoClassificacao] = ()
    ) -> list[Classificacao | None]:
        if not itens:
            return []
        lista = await self._lista()
        texto_lista = "\n".join(f"- {c}: {d}" for c, d in lista.items())
        texto_itens = "\n".join(f"{i.numero}. {i.descricao}" for i in itens)
        prompt = (
            "Você é um assistente fiscal brasileiro da reforma tributária (LC 214/2025). Para cada produto de "
            "supermercado/farmácia abaixo, escolha o NCM (8 dígitos) mais provável e a cClassTrib da CBS/IBS, "
            "SOMENTE desta lista fechada:\n" + texto_lista + "\n"
            "Use 000001 quando não houver redução. Anexo I = cesta básica nacional (arroz, feijão, leite, café, "
            "açúcar, farinhas, massas, pão francês, manteiga, óleo de soja, carnes, ovos...). Anexo XV = hortícolas, "
            "frutas e ovos. Anexo VII = outros alimentos com redução de 60%. Anexo VIII = higiene pessoal e limpeza "
            "com redução de 60%. Dê confianca de 0 a 1, motivo curto em português e a categoria.\n"
            "Produtos:\n" + texto_itens
        )
        schema = {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "object", "properties": {
            "numero": {"type": "integer"},
            "ncm": {"type": "string", "pattern": "^[0-9]{8}$"},
            "c_class_trib": {"type": "string", "enum": list(lista)},
            "categoria": {"type": "string", "enum": CATEGORIAS},
            "confianca": {"type": "number"},
            "motivo": {"type": "string"},
        }, "required": ["numero", "ncm", "c_class_trib", "categoria", "confianca", "motivo"]}}}, "required": ["itens"]}
        dados = await self._chat(prompt, schema)
        por_numero = {int(r.get("numero", 0)): r for r in dados.get("itens") or [] if isinstance(r, dict)}
        return [await self._conferir(por_numero.get(i.numero)) for i in itens]

    async def _conferir(self, r: dict[str, Any] | None) -> Classificacao | None:
        """Confere a escolha da IA na tabela oficial; par inválido cai para a alíquota padrão."""
        if r is None:
            return None
        ncm = re.sub(r"\D", "", str(r.get("ncm") or ""))
        cct = str(r.get("c_class_trib") or "")
        if len(ncm) != 8 or cct not in LISTA_FECHADA:
            return None
        conf = min(max(float(r.get("confianca") or 0), 0.0), 1.0)
        motivo = str(r.get("motivo") or "").strip()[:200] or "sem motivo"
        cat = r.get("categoria") if r.get("categoria") in CATEGORIAS else "outros"
        try:
            if not await self._validador.ncm_existe(ncm, DATA_TABELAS):
                return None
            if not await self._validador.par_valido(ncm, cct, DATA_TABELAS):
                if cct == PADRAO or not await self._validador.par_valido(ncm, PADRAO, DATA_TABELAS):
                    return None
                motivo = f"{motivo} (IA sugeriu {cct}, mas a tabela oficial não vincula o NCM {ncm}: alíquota padrão)"
                cct, conf = PADRAO, min(conf, 0.3)
        except CalculadoraIndisponivel:
            motivo, conf = f"{motivo} (não conferido na tabela oficial)", min(conf, 0.5)
        return Classificacao(ncm=ncm, c_class_trib=cct, cst_ibscbs=cct[:3], confianca=round(conf, 2),
                             motivo=motivo, categoria=cat)  # type: ignore[arg-type]
