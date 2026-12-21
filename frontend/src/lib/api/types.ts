/**
 * Contrato HTTP do backend (FastAPI do Forja). Espelha backend/app/models.py.
 * Dinheiro e percentuais chegam como string decimal (Decimal do pydantic) ou number:
 * use `toNum` de `@/lib/format` para ler.
 */

export type Decimal = string | number;

export type Id = string | number;

export interface Usuario {
  id: Id;
  nome: string;
  email: string;
  demo: boolean;
}

export interface Conta extends Usuario {
  criado_em: string;
  total_notas: number;
}

export type TipoDocumento = "NF-e" | "NFC-e" | "NFS-e";

/** Nota real de fonte pública (GET /exemplos). */
export interface ExemploPublico {
  id: string;
  tipo: TipoDocumento;
  titulo: string;
  emitente: string;
  uf?: string | null;
  fonte: string;
  fonte_url?: string | null;
  destaque: string;
  /** foto (cupom) só aparece quando o servidor roda com IA de visão */
  formato?: "xml" | "foto";
  qtd_itens?: number | null;
  total?: Decimal | null;
}

export interface Sessao {
  token: string;
  usuario: Usuario;
}

export type Origem = "xml" | "qr" | "foto" | "chave";
export type Regime = "lucro_real" | "lucro_presumido";
export type Categoria = "alimentos" | "bebidas" | "limpeza" | "higiene" | "hortifruti" | "padaria" | "outros";
export type Tratamento2027 = "zero" | "reduzida" | "padrao" | "seletivo";

/** nota: NCM veio na nota; tabela: NCM da nota cruzado com a tabela oficial (sem IA); ia: estimado pela IA */
export type FonteClassificacao = "nota" | "tabela" | "ia" | "usuario" | "padrao";

export interface Classificacao {
  fonte?: FonteClassificacao | null;
  ncm: string;
  c_class_trib: string;
  cst_ibscbs: string;
  /** 0 a 1 */
  confianca: number;
  motivo: string;
  estimativa: boolean;
}

export interface Item {
  numero: number;
  descricao: string;
  codigo?: string | null;
  quantidade: Decimal;
  unidade: string;
  valor_unitario?: Decimal | null;
  valor_total: Decimal;
  ncm?: string | null;
  classificacao?: Classificacao | null;
  /** nome amigável, ex.: "Arroz branco tipo 1, 5 kg" */
  nome?: string | null;
  categoria?: Categoria | null;
}

export interface Emitente {
  cnpj?: string | null;
  municipio_ibge?: string | null;
  regime_tributario?: string | null;
  nome?: string | null;
  uf?: string | null;
  endereco?: string | null;
}

export interface Nota {
  origem: Origem;
  modelo?: "55" | "65" | "nfse" | null;
  chave?: string | null;
  uf?: string | null;
  numero?: string | null;
  serie?: string | null;
  forma_pagamento?: string | null;
  emitente: Emitente;
  /** ISO 8601 */
  data_emissao?: string | null;
  itens: Item[];
  total?: Decimal | null;
  /** soma dos itens (o total pode ter frete, IPI, ST e desconto a mais) */
  soma_itens?: Decimal | null;
  /** só NF-e com ICMSTot: como o total se forma a partir dos itens */
  composicao_total?: ComposicaoTotal | null;
  avisos: string[];
}

export interface ComposicaoTotal {
  produtos: Decimal;
  frete: Decimal;
  seguro: Decimal;
  outros: Decimal;
  ipi: Decimal;
  st: Decimal;
  desconto: Decimal;
  total: Decimal;
  /** total menos a soma dos itens */
  diferenca: Decimal;
  /** null quando o total é a soma dos itens */
  explicacao: string | null;
}

export interface Premissas {
  regime: Regime;
  aliquota_pis_cofins: Decimal;
  cbs_2027: Decimal;
  ibs_uf_2027: Decimal;
  ibs_mun_2027: Decimal;
  dh_fato_gerador_2027: string;
  notas: string[];
}

export interface ImpostoItem {
  numero: number;
  descricao: string;
  valor: Decimal;
  fonte_classificacao?: FonteClassificacao | null;
  ncm?: string | null;
  c_class_trib?: string | null;
  /** "nota": PIS/Cofins de hoje veio da própria NF-e; "premissa": calculado pelo regime */
  fonte_hoje?: "nota" | "premissa" | null;
  hoje?: Decimal | null;
  cbs?: Decimal | null;
  ibs?: Decimal | null;
  imposto_seletivo?: Decimal | null;
  ano_2027?: Decimal | null;
  estado_calculadora?: string | null;
  /** null se o item não foi calculado (motivo em avisos) */
  tratamento_2027?: Tratamento2027 | null;
  /** por que o item paga (ou não) em 2027; o selo usa o rótulo, nunca a alíquota */
  motivo_2027?: MotivoTratamento | null;
  avisos: string[];
}

/** de onde veio a nota processada (o campo "origem" de Nota é outro: foto, xml, qr...) */
export type OrigemNota = "usuario" | "ficticia" | "exemplo_publico";

export interface MotivoTratamento {
  /** exportacao_imune, cesta_basica, hortifruti, isento, imune, reducao_60, aliquota_zero, padrao... */
  codigo: string;
  /** curto, para o selo */
  rotulo: string;
  /** frase para a dica */
  detalhe: string;
}

export interface ComparacaoImpostos {
  estimativa: boolean;
  premissas: Premissas;
  itens: ImpostoItem[];
  total_hoje: Decimal;
  total_2027: Decimal;
  diferenca: Decimal;
  itens_calculados: number;
  itens_sem_calculo: number;
  /** quando hoje e 2027 são ambos zero */
  motivo_sem_imposto?: string | null;
  avisos: string[];
}

/** O que a chave de acesso revela sozinha (POST /notas/chave). */
export interface ChaveInfo {
  chave: string;
  codigo_uf: string;
  uf: string | null;
  /** "2026-12" */
  ano_mes: string;
  cnpj: string;
  modelo: string;
  tipo_documento: string;
  serie: string;
  numero: string;
  tipo_emissao: string;
  codigo_numerico: string;
  dv: string;
  dv_valido: boolean;
}

export interface NotaResultado {
  /** null na nota de exemplo (não é gravada) */
  id: Id | null;
  criado_em: string;
  /** "parcial": só a chave foi lida (POST /notas/chave fora do RS), id null e itens [] */
  status: "processada" | "parcial";
  ficticia: boolean;
  /** de onde veio a nota; "exemplo_publico" mostra o selo de exemplo público */
  origem?: OrigemNota;
  nota: Nota;
  impostos: ComparacaoImpostos | null;
  chave_info?: ChaveInfo | null;
  /** só no navegador: slug do exemplo público que gerou a nota, para recalcular o regime */
  exemplo_publico?: string;
}

export interface NotaResumo {
  id: Id;
  loja: string;
  data_emissao: string;
  qtd_itens: number;
  total: Decimal;
  ficticia: boolean;
  origem?: OrigemNota;
}

/** Filtro de GET /notas: datas YYYY-MM-DD, inclusivas, por data de emissão. */
export interface FiltroNotas {
  busca?: string;
  de?: string;
  ate?: string;
  limite?: number;
  offset?: number;
}

/** Uma página da lista; `total` vem do X-Total-Count e já respeita o filtro. */
export interface PaginaNotas {
  notas: NotaResumo[];
  total: number;
}

/** Linha da tabela oficial de NCM (GET /ncm?busca=). */
export interface NcmOpcao {
  ncm: string;
  descricao: string;
  caminho?: string | null;
}

/** Correção manual de um item (PATCH /notas/{id}/itens/{n}); vira regra da conta. */
export interface CorrecaoItem {
  nome?: string;
  categoria?: Categoria;
  ncm?: string;
  c_class_trib?: string;
}

export interface PontoDia {
  dia: number;
  valor: Decimal;
}

export interface Gastos {
  mes: string;
  ate_dia: number;
  total: Decimal;
  total_anterior_mesmo_periodo: Decimal;
  variacao_pct: Decimal;
  notas_lidas: number;
  imposto_federal_estimado: Decimal;
  acumulado: { atual: PontoDia[]; anterior: PontoDia[] };
  categorias: { categoria: Categoria; total: Decimal; variacao_pct: Decimal }[];
  /** frete, IPI, ST e outras despesas menos desconto: categorias + fora_dos_itens = total */
  fora_dos_itens?: Decimal;
  precos: { produto: string; categoria: Categoria; historico: { mes: string; preco: Decimal }[] }[];
  ultimas_notas: NotaResumo[];
  dica: { titulo: string; texto: string } | null;
}

/** Erro do backend (RFC 7807, application/problem+json): `detail` em pt-BR e o status HTTP. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** O que as telas usam. Implementado por `http.ts` (backend real) e `mock.ts`. */
export interface NotinhaApi {
  cadastrar(dados: { nome: string; email: string; senha: string }): Promise<Sessao>;
  entrar(dados: { email: string; senha: string }): Promise<Sessao>;
  entrarDemo(): Promise<Sessao>;
  sair(token: string): Promise<void>;

  lerFoto(token: string, arquivo: File, regime?: Regime): Promise<NotaResultado>;
  lerXml(token: string, arquivo: File, regime?: Regime): Promise<NotaResultado>;
  lerQr(token: string, url: string, regime?: Regime): Promise<NotaResultado>;
  /** completa (status "processada") se for NFC-e do RS; senão "parcial": id null, itens [] e chave_info */
  lerChave(token: string, chave: string, regime?: Regime): Promise<NotaResultado>;
  lerExemplo(token: string, regime?: Regime): Promise<NotaResultado>;
  listarNotas(token: string, filtro?: FiltroNotas): Promise<PaginaNotas>;
  /** CSV com uma linha por item (separador ;, decimal com vírgula, UTF-8 com BOM) */
  exportarNotasCsv(token: string, filtro?: FiltroNotas): Promise<Blob>;
  corrigirItem(token: string, id: Id, numero: number, correcao: CorrecaoItem): Promise<NotaResultado>;
  buscarNcm(token: string, busca: string): Promise<NcmOpcao[]>;
  excluirNota(token: string, id: Id): Promise<void>;
  obterNota(token: string, id: Id, regime?: Regime): Promise<NotaResultado>;

  gastos(token: string, mes?: string): Promise<Gastos>;

  obterConta(token: string): Promise<Conta>;
  /** trocar o e-mail exige senha_atual */
  atualizarConta(token: string, dados: { nome?: string; email?: string; senha_atual?: string }): Promise<Usuario>;
  /** devolve sessão nova: todas as antigas param de valer */
  trocarSenha(token: string, dados: { senha_atual: string; senha_nova: string }): Promise<Sessao>;
  excluirConta(token: string, senha: string): Promise<void>;

  listarExemplos(token: string): Promise<ExemploPublico[]>;
  lerExemploPublico(token: string, id: string, regime?: Regime): Promise<NotaResultado>;
}
