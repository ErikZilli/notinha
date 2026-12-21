"""Modelos de dados da nota (NF-e, NFC-e) e dos itens."""
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, computed_field

Origem = Literal["xml", "qr", "foto", "chave"]
Categoria = Literal["alimentos", "bebidas", "limpeza", "higiene", "hortifruti", "padaria", "outros"]
Tratamento2027 = Literal["zero", "reduzida", "padrao", "seletivo"]


class IbsCbs(BaseModel):
    """Grupo IBSCBS do item (NT 2025.002), quando a nota já traz."""

    cst: str | None = None
    c_class_trib: str | None = None
    v_bc: Decimal | None = None
    p_ibs_uf: Decimal | None = None
    p_ibs_mun: Decimal | None = None
    p_cbs: Decimal | None = None
    p_red_ibs_uf: Decimal | None = None
    p_red_ibs_mun: Decimal | None = None
    p_red_cbs: Decimal | None = None
    v_ibs_uf: Decimal | None = None
    v_ibs_mun: Decimal | None = None
    v_ibs: Decimal | None = None
    v_cbs: Decimal | None = None


class Classificacao(BaseModel):
    """Classificação fiscal estimada por IA (cupom não traz NCM)."""

    ncm: str
    c_class_trib: str
    cst_ibscbs: str
    confianca: float = Field(ge=0, le=1)
    motivo: str
    categoria: Categoria | None = None
    nome: str | None = None  # nome amigável sugerido pela IA
    fonte: Literal["ia", "tabela", "usuario"] = "ia"  # tabela: NCM da nota cruzado com a tabela oficial
    estimativa: bool = True


class Item(BaseModel):
    numero: int
    descricao: str
    nome: str | None = None  # nome amigável para a tela
    categoria: Categoria | None = None
    codigo: str | None = None
    quantidade: Decimal = Decimal("1")
    unidade: str = "UN"
    valor_unitario: Decimal | None = None
    valor_total: Decimal
    ncm: str | None = None
    nbs: str | None = None  # serviço (NFS-e)
    cfop: str | None = None
    cst_icms: str | None = None
    cst_pis: str | None = None
    cst_cofins: str | None = None
    v_icms: Decimal | None = None
    v_pis: Decimal | None = None
    v_cofins: Decimal | None = None
    ibscbs: IbsCbs | None = None
    classificacao: Classificacao | None = None


class Retencoes(BaseModel):
    irrf: Decimal | None = None
    csll: Decimal | None = None
    cp: Decimal | None = None
    pis: Decimal | None = None
    cofins: Decimal | None = None
    total: Decimal | None = None


class DadosServico(BaseModel):
    """Campos próprios da NFS-e (padrão nacional, leiaute 1.01). CPF do tomador nunca é exposto."""

    codigo_tributacao_nacional: str | None = None
    descricao_tributacao: str | None = None
    nbs: str | None = None
    descricao_nbs: str | None = None
    municipio_incidencia: str | None = None
    competencia: str | None = None
    simples_nacional: bool | None = None
    tomador_nome: str | None = None
    tomador_documento: str | None = None
    iss_base: Decimal | None = None
    iss_aliquota: Decimal | None = None
    iss_valor: Decimal | None = None
    iss_retido: bool | None = None
    retencoes: Retencoes = Field(default_factory=Retencoes)
    valor_liquido: Decimal | None = None
    cbs_informada: Decimal | None = None
    ibs_informado: Decimal | None = None


class ComposicaoTotal(BaseModel):
    """Como o total da NF-e (vNF) se forma a partir dos itens (vProd)."""

    produtos: Decimal
    frete: Decimal = Decimal("0")
    seguro: Decimal = Decimal("0")
    outros: Decimal = Decimal("0")
    ipi: Decimal = Decimal("0")
    st: Decimal = Decimal("0")
    desconto: Decimal = Decimal("0")
    total: Decimal
    diferenca: Decimal = Decimal("0")  # total - soma dos itens
    explicacao: str | None = None


class Emitente(BaseModel):
    cnpj: str | None = None
    nome: str | None = None
    uf: str | None = None
    municipio_ibge: str | None = None
    endereco: str | None = None
    regime_tributario: str | None = None  # declarado no CNPJ (BrasilAPI), quando houver


class Nota(BaseModel):
    origem: Origem
    modelo: Literal["55", "65", "nfse"] | None = None
    chave: str | None = None
    uf: str | None = None
    numero: str | None = None
    serie: str | None = None
    emitente: Emitente = Field(default_factory=Emitente)
    data_emissao: datetime | None = None
    itens: list[Item] = Field(default_factory=list)
    total: Decimal | None = None
    desconto: Decimal | None = None
    tributos_aproximados: Decimal | None = None
    servico: "DadosServico | None" = None
    composicao_total: ComposicaoTotal | None = None
    avisos: list[str] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def soma_itens(self) -> Decimal:
        return sum((i.valor_total for i in self.itens), Decimal("0.00"))


class Premissas(BaseModel):
    regime: str
    aliquota_pis_cofins: Decimal
    cbs_2027: Decimal
    ibs_uf_2027: Decimal
    ibs_mun_2027: Decimal
    dh_fato_gerador_2027: datetime
    notas: list[str] = Field(default_factory=list)


class MotivoTratamento(BaseModel):
    codigo: str  # exportacao_imune, cesta_basica, hortifruti, isento, imune, reducao_60, aliquota_zero, padrao...
    rotulo: str  # curto, para o selo
    detalhe: str  # frase para a dica


class ImpostoItem(BaseModel):
    numero: int
    descricao: str
    valor: Decimal
    fonte_classificacao: Literal["nota", "ia", "tabela", "usuario", "padrao"] | None = None
    ncm: str | None = None
    nbs: str | None = None
    c_class_trib: str | None = None
    fonte_hoje: Literal["nota", "premissa"] | None = None
    hoje: Decimal | None = None
    cbs: Decimal | None = None
    ibs: Decimal | None = None
    imposto_seletivo: Decimal | None = None
    ano_2027: Decimal | None = None
    tratamento_2027: Tratamento2027 | None = None
    motivo_2027: MotivoTratamento | None = None
    estado_calculadora: str | None = None
    avisos: list[str] = Field(default_factory=list)


class ComparacaoImpostos(BaseModel):
    estimativa: bool = True
    premissas: Premissas
    itens: list[ImpostoItem]
    total_hoje: Decimal
    total_2027: Decimal
    diferenca: Decimal
    itens_calculados: int
    itens_sem_calculo: int
    motivo_sem_imposto: str | None = None  # quando hoje e 2027 são ambos zero
    avisos: list[str] = Field(default_factory=list)


class ChaveInfo(BaseModel):
    """O que a chave de acesso de 44 dígitos revela sozinha."""

    chave: str
    codigo_uf: str
    uf: str | None
    ano_mes: str
    cnpj: str
    modelo: str
    tipo_documento: str
    serie: str
    numero: str
    tipo_emissao: str
    codigo_numerico: str
    dv: str
    dv_valido: bool


class NotaProcessada(BaseModel):
    id: int | None = None
    criado_em: datetime | None = None
    status: Literal["processada", "parcial"]
    ficticia: bool = False  # só o que nós inventamos
    origem: Literal["usuario", "ficticia", "exemplo_publico"] = "usuario"
    nota: Nota
    impostos: ComparacaoImpostos | None = None
    chave_info: "ChaveInfo | None" = None
