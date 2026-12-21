"""Cliente HTTP da calculadora oficial da Receita (calculadora-rtc-regime-regular)."""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

ROTA_OBSERVABILIDADE = "/api/calculadora/observabilidade/regime-geral"
ROTA_DADOS = "/api/calculadora/dados-abertos"
ESTADOS_CALCULADOS = frozenset({"CALCULADO", "CALCULO_SIMULADO"})


class CalculadoraIndisponivel(Exception):
    """Calculadora fora do ar ou com falha interna."""


@dataclass(frozen=True)
class AliquotasNominais:
    cbs: Decimal
    ibs_uf: Decimal
    ibs_mun: Decimal
    is_ad_valorem: Decimal = Decimal("0")


@dataclass(frozen=True)
class ImpostoSeletivoItem:
    cst: str
    c_class_trib: str


@dataclass(frozen=True)
class ItemCalculo:
    """Bem leva ncm; serviço leva nbs."""

    numero: int
    ncm: str | None
    cst: str
    c_class_trib: str
    base_calculo: Decimal
    quantidade: Decimal
    unidade: str
    imposto_seletivo: ImpostoSeletivoItem | None = None
    nbs: str | None = None


@dataclass(frozen=True)
class OperacaoCalculo:
    id: str
    dh_fato_gerador: datetime
    municipio: str
    uf: str
    itens: list[ItemCalculo]
    aliquotas: AliquotasNominais

    def para_json(self) -> dict[str, Any]:
        a = self.aliquotas
        itens = []
        for i in self.itens:
            nominais: dict[str, Any] = {
                "cbs": float(a.cbs), "ibsEstadual": float(a.ibs_uf), "ibsMunicipal": float(a.ibs_mun),
            }
            corpo: dict[str, Any] = {"numero": i.numero}
            if i.ncm:
                corpo["ncm"] = i.ncm
            else:
                corpo["nbs"] = i.nbs
            corpo.update({"cst": i.cst, "cClassTrib": i.c_class_trib, "baseCalculo": float(i.base_calculo)})
            if i.ncm:
                corpo.update({"quantidade": float(i.quantidade), "unidade": i.unidade})
            if i.imposto_seletivo is not None:
                corpo["impostoSeletivo"] = {
                    "cst": i.imposto_seletivo.cst, "cClassTrib": i.imposto_seletivo.c_class_trib,
                    "baseCalculo": float(i.base_calculo), "quantidade": float(i.quantidade),
                    "unidade": i.unidade,
                }
                nominais["impostoSeletivo"] = {"adValorem": float(a.is_ad_valorem)}
            corpo["aliquotasNominais"] = nominais
            itens.append(corpo)
        return {
            "id": self.id,
            "versao": "1.0.0",
            "dhFatoGerador": self.dh_fato_gerador.isoformat(),
            "municipio": int(self.municipio),
            "uf": self.uf,
            "itens": itens,
        }


@dataclass(frozen=True)
class ErroItem:
    codigo: str
    titulo: str
    detalhe: str


@dataclass
class ResultadoItem:
    numero: int
    estado: str
    v_cbs: Decimal | None = None
    v_ibs: Decimal | None = None
    v_is: Decimal | None = None
    p_cbs: Decimal | None = None
    p_red_cbs: Decimal | None = None
    erros: list[ErroItem] = field(default_factory=list)

    @property
    def calculado(self) -> bool:
        return self.estado in ESTADOS_CALCULADOS


@dataclass
class ResultadoCalculo:
    itens: list[ResultadoItem]

    @property
    def total_cbs(self) -> Decimal:
        return sum((i.v_cbs or Decimal("0") for i in self.itens if i.calculado), Decimal("0"))

    @property
    def total_ibs(self) -> Decimal:
        return sum((i.v_ibs or Decimal("0") for i in self.itens if i.calculado), Decimal("0"))


def _d(valor: Any) -> Decimal | None:
    if valor is None:
        return None
    try:
        return Decimal(str(valor))
    except InvalidOperation:
        return None


def _get(obj: Any, *chaves: str) -> Any:
    for c in chaves:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(c)
    return obj


def _resultado_item(obj: dict[str, Any]) -> ResultadoItem:
    trib = obj.get("tribCalc") or {}
    g = _get(trib, "IBSCBS", "gIBSCBS")
    item = ResultadoItem(numero=int(obj.get("nObj", 0)), estado=str(obj.get("estadoItem", "")))
    if item.calculado:
        item.v_cbs = _d(_get(g, "gCBS", "vCBS"))
        item.v_ibs = _d(_get(g, "vIBS"))
        item.p_cbs = _d(_get(g, "gCBS", "pCBS"))
        item.p_red_cbs = _d(_get(g, "gCBS", "gRed", "pRedAliq"))
        item.v_is = _d(_get(trib, "IS", "vIS"))
    item.erros = [
        ErroItem(codigo=str(e.get("code", "")), titulo=str(e.get("title", "")), detalhe=str(e.get("detail", "")))
        for e in obj.get("erros") or []
    ]
    return item


class CalculadoraClient:
    def __init__(self, base_url: str, http: httpx.AsyncClient, timeout: float = 15.0) -> None:
        self._base = base_url.rstrip("/")
        self._http = http
        self._timeout = timeout

    async def calcular(self, operacao: OperacaoCalculo) -> ResultadoCalculo:
        try:
            resp = await self._http.post(
                self._base + ROTA_OBSERVABILIDADE, json=operacao.para_json(), timeout=self._timeout
            )
        except httpx.HTTPError as exc:
            raise CalculadoraIndisponivel(f"sem conexão com a calculadora: {exc.__class__.__name__}") from exc
        if resp.status_code != 200:
            raise CalculadoraIndisponivel(f"calculadora respondeu {resp.status_code}")
        dados = resp.json()
        return ResultadoCalculo(itens=[_resultado_item(o) for o in dados.get("objetos") or []])

    async def _get_json(self, rota: str, params: dict[str, str]) -> Any:
        try:
            resp = await self._http.get(self._base + ROTA_DADOS + rota, params=params, timeout=self._timeout)
        except httpx.HTTPError as exc:
            raise CalculadoraIndisponivel(f"sem conexão com a calculadora: {exc.__class__.__name__}") from exc
        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            raise CalculadoraIndisponivel(f"calculadora respondeu {resp.status_code}")
        return resp.json()

    async def ncm_existe(self, ncm: str, data: str) -> bool:
        return await self._get_json("/ncm", {"ncm": ncm, "data": data}) is not None

    async def par_valido(self, ncm: str, c_class_trib: str, data: str) -> bool:
        """NCM vinculada à cClassTrib na data (tabela oficial)."""
        dados = await self._get_json(
            "/classificacoes-tributarias/ncm-aplicavel",
            {"cClassTrib": c_class_trib, "ncm": ncm, "dataOcorrenciaFatoGerador": data},
        )
        return bool(dados and dados.get("valido"))

    async def classificacoes(self, data: str) -> dict[str, str]:
        """cClassTrib -> descrição oficial (CBS/IBS)."""
        dados = await self._get_json("/classificacoes-tributarias/cbs-ibs", {"data": data}) or []
        return {str(c["codigo"]): str(c["descricao"]) for c in dados}
