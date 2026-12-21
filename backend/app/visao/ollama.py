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
from app.classificacao.pipeline import ClassificadorNcm
from app.impostos.por_ncm import ClassificadorPorNcm, ncm_compativel
from app.visao.base import OpcaoClassificacao
from app.visao.ncm_busca import IndiceNcm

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


LOTE = 4


class ProvedorOllama:
    nome = "ollama"

    def __init__(
        self, http: httpx.AsyncClient, validador: ValidadorFiscal,
        base_url: str = URL_PADRAO, modelo: str = MODELO_PADRAO, timeout: float = 300.0,
        indice: IndiceNcm | None = None, classificador: "ClassificadorNcm | None" = None,
    ) -> None:
        self._classificador = classificador
        self._http, self._validador = http, validador
        self._base, self.modelo, self._timeout = base_url.rstrip("/"), modelo, timeout
        self._descricoes: dict[str, str] | None = None
        self._indice = indice
        self._cache_validos: dict[str, list[str]] = {}

    async def _chat(self, conteudo: str, schema: dict[str, Any], imagem: bytes | None = None) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": "user", "content": conteudo}
        if imagem is not None:
            msg["images"] = [base64.b64encode(imagem).decode()]
        try:
            resp = await self._http.post(self._base + "/api/chat", timeout=self._timeout, json={
                "model": self.modelo, "stream": False, "format": schema, "messages": [msg],
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 2048},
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
        """Três passos, todos de listas fechadas:
        1. o modelo traduz a descrição do cupom para termos da tabela NCM;
        2. a busca local devolve NCM candidatos da tabela oficial e o modelo escolhe um;
        3. a calculadora diz quais cClassTrib da lista valem para aquele NCM e o modelo escolhe entre eles.
        """
        if not itens:
            return []
        if self._classificador is not None:
            return await self._classificar_em_camadas(itens)
        if self._indice is None:
            return [None for _ in itens]
        if len(itens) > LOTE:  # lotes pequenos: o 7B corta a resposta quando o prompt fica longo
            saida: list[Classificacao | None] = []
            for i in range(0, len(itens), LOTE):
                saida += await self.classificar_itens(itens[i:i + LOTE], opcoes)
            return saida
        termos = await self._termos_ncm(itens)
        candidatos = {i.numero: self._indice.buscar(f"{i.descricao} {termos.get(i.numero, '')}", 12) for i in itens}
        escolha_ncm = await self._escolher_ncm(itens, candidatos)
        validos: dict[int, list[str]] = {}
        for i in itens:
            ncm = escolha_ncm.get(i.numero, {}).get("ncm")
            validos[i.numero] = await self._ccts_validos(ncm) if ncm else []
        escolha_cct = await self._escolher_cct([i for i in itens if validos[i.numero]], escolha_ncm, validos)
        resultado: list[Classificacao | None] = []
        for i in itens:
            n, c = escolha_ncm.get(i.numero), escolha_cct.get(i.numero)
            if not n or not c:
                resultado.append(None)
                continue
            conf = min(float(n.get("confianca") or 0), float(c.get("confianca") or 0), 1.0)
            motivo = f"{n.get('motivo', '').strip()} {c.get('motivo', '').strip()}".strip()[:240] or "sem motivo"
            cat = c.get("categoria") if c.get("categoria") in CATEGORIAS else "outros"
            resultado.append(Classificacao(ncm=n["ncm"], c_class_trib=c["c_class_trib"], cst_ibscbs=c["c_class_trib"][:3],
                                           confianca=round(max(conf, 0.0), 2), motivo=motivo, categoria=cat,
                                           nome=str(c.get("nome") or "").strip()[:80] or None))  # type: ignore[arg-type]
        return resultado

    async def _classificar_em_camadas(self, itens: Sequence[Item]) -> list[Classificacao | None]:
        """NCM pelas camadas (dicionário, vizinhos, modelo de texto); cClassTrib pela tabela oficial."""
        assert self._classificador is not None
        resultados = await self._classificador.classificar([i.descricao for i in itens])
        tabela = ClassificadorPorNcm(self._validador)  # type: ignore[arg-type]
        saida: list[Classificacao | None] = []
        for item, r in zip(itens, resultados, strict=True):
            if not r.ncm:
                saida.append(None)
                continue
            try:
                t = await tabela.classificar(r.ncm, item.cfop)
            except CalculadoraIndisponivel:
                saida.append(None)
                continue
            camada = {"dicionario": "dicionário", "semantica": "busca em notas reais", "modelo": "modelo de texto"}
            saida.append(Classificacao(
                ncm=r.ncm, c_class_trib=t.c_class_trib, cst_ibscbs=t.cst_ibscbs, categoria=t.categoria,
                confianca=round(min(r.confianca, 1.0) * (1.0 if t.confianca >= 0.7 else 0.8), 2),
                motivo=f"NCM por {camada.get(r.camada or '', 'IA')}: {r.motivo} {t.motivo}".strip()[:300]))
        return saida

    async def _termos_ncm(self, itens: Sequence[Item]) -> dict[int, str]:
        prompt = (
            "Para cada produto de cupom fiscal abaixo, escreva de 3 a 8 palavras em português como o produto "
            "aparece na Tabela NCM (nomenclatura oficial de mercadorias), sem marcas. Exemplos: "
            "'REFRIG COLA 2L' -> 'águas gaseificadas adicionadas de açúcar refrigerante'; "
            "'CREME DENTAL' -> 'dentifrícios preparações para higiene bucal'.\n"
            + "\n".join(f"{i.numero}. {i.descricao}" for i in itens)
        )
        schema = {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "object", "properties": {
            "numero": {"type": "integer"}, "termos": {"type": "string"}}, "required": ["numero", "termos"]}}},
            "required": ["itens"]}
        dados = await self._chat(prompt, schema)
        return {int(r.get("numero", 0)): str(r.get("termos") or "") for r in dados.get("itens") or [] if isinstance(r, dict)}

    async def _escolher_ncm(self, itens: Sequence[Item], candidatos: dict) -> dict[int, dict]:
        blocos = []
        for i in itens:
            opcoes = "\n".join(f"   - {c.ncm}: {c.texto}" for c in candidatos[i.numero]) or "   (nenhum)"
            blocos.append(f"{i.numero}. {i.descricao}\n{opcoes}")
        prompt = (
            "Escolha o NCM certo de cada produto SOMENTE entre as opções listadas abaixo dele (tabela oficial). "
            "Dê confianca de 0 a 1 e um motivo curto em português. Se nenhuma opção servir, use ncm vazio.\n\n"
            + "\n\n".join(blocos)
        )
        schema = {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "object", "properties": {
            "numero": {"type": "integer"}, "ncm": {"type": "string"}, "confianca": {"type": "number"},
            "motivo": {"type": "string"}}, "required": ["numero", "ncm", "confianca", "motivo"]}}}, "required": ["itens"]}
        dados = await self._chat(prompt, schema)
        saida: dict[int, dict] = {}
        for r in dados.get("itens") or []:
            if not isinstance(r, dict):
                continue
            num, ncm = int(r.get("numero", 0)), re.sub(r"\D", "", str(r.get("ncm") or ""))
            if ncm in {c.ncm for c in candidatos.get(num, [])}:  # lista fechada: fora dela é descartado
                saida[num] = {**r, "ncm": ncm}
        return saida

    async def _ccts_validos(self, ncm: str) -> list[str]:
        if ncm not in self._cache_validos:
            try:
                self._cache_validos[ncm] = [c for c in LISTA_FECHADA if ncm_compativel(c, ncm)
                                            and await self._validador.par_valido(ncm, c, DATA_TABELAS)]
            except CalculadoraIndisponivel:
                return []
        return self._cache_validos[ncm]

    async def _escolher_cct(self, itens: Sequence[Item], escolha_ncm: dict, validos: dict) -> dict[int, dict]:
        if not itens:
            return {}
        lista = await self._lista()
        blocos = []
        for i in itens:
            opcoes = "\n".join(f"   - {c}: {lista.get(c, '')}" for c in validos[i.numero])
            blocos.append(f"{i.numero}. {i.descricao} (NCM {escolha_ncm[i.numero]['ncm']})\n{opcoes}")
        prompt = (
            "Reforma tributária (LC 214/2025): escolha a classificação tributária (cClassTrib) da CBS/IBS de cada "
            "produto SOMENTE entre as opções abaixo dele, que já são as permitidas para o NCM pela tabela oficial. "
            "000001 = tributação integral, sem redução. Anexo I = cesta básica nacional. Anexo XV = hortícolas, "
            "frutas e ovos. Anexo VII = outros alimentos (redução de 60%). Anexo VIII = higiene pessoal e limpeza "
            "(redução de 60%). Medicamentos registrados na Anvisa têm redução. IMPORTANTE: as opções já foram "
            "filtradas pela tabela oficial; se aparece uma opção com redução, o NCM está listado naquele anexo, então "
            "prefira a redução e só escolha 000001 se o produto claramente não for do tipo descrito no anexo. Dê categoria, confianca de 0 a 1, motivo curto e nome amigável do produto "
            "com a embalagem entre parênteses, sem marca, ex.: 'Arroz branco tipo 1 (5 kg)'.\n\n" + "\n\n".join(blocos)
        )
        schema = {"type": "object", "properties": {"itens": {"type": "array", "items": {"type": "object", "properties": {
            "numero": {"type": "integer"}, "c_class_trib": {"type": "string", "enum": LISTA_FECHADA},
            "categoria": {"type": "string", "enum": CATEGORIAS}, "confianca": {"type": "number"},
            "motivo": {"type": "string"}, "nome": {"type": "string"}},
            "required": ["numero", "c_class_trib", "categoria", "confianca", "motivo", "nome"]}}},
            "required": ["itens"]}
        dados = await self._chat(prompt, schema)
        saida: dict[int, dict] = {}
        for r in dados.get("itens") or []:
            if isinstance(r, dict) and r.get("c_class_trib") in validos.get(int(r.get("numero", 0)), []):
                saida[int(r["numero"])] = r
        for i in itens:  # o modelo escolheu fora das válidas ou pulou: fica a padrão, com confiança baixa
            if i.numero not in saida and PADRAO in validos[i.numero]:
                saida[i.numero] = {"c_class_trib": PADRAO, "categoria": "outros", "confianca": 0.3,
                                   "motivo": "Sem escolha válida da IA: alíquota padrão."}
        return saida
