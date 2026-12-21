/**
 * Dados de exemplo FICTÍCIOS (loja, cupom e valores), os mesmos do design/mockup.html.
 * Usados pelo mock enquanto o backend não expõe todos os endpoints.
 */
import { motivoMock } from "./mock-motivos";
import { montarChave } from "@/lib/chave";
import { r2 } from "@/lib/format";
import type { Categoria, Gastos, ImpostoItem, NotaResultado, NotaResumo, Regime, Tratamento2027 } from "./types";

interface ItemFixture {
  cod: string;
  cupom: string;
  nome: string;
  q: number;
  un: number;
  cat: Categoria;
  ncm: string;
  cct: string;
  conf: number;
  trat: Tratamento2027;
  motivo: string;
}

const ITENS: ItemFixture[] = [
  { cod: "001", cupom: "ARROZ BRANCO T1 5KG", nome: "Arroz branco tipo 1 (5 kg)", q: 1, un: 27.9, cat: "alimentos", ncm: "10063021", cct: "200003", conf: 0.98, trat: "zero", motivo: "Arroz: cesta básica nacional, redução de 100%" },
  { cod: "002", cupom: "FEIJAO CARIOCA 1KG", nome: "Feijão carioca (1 kg)", q: 2, un: 8.49, cat: "alimentos", ncm: "07133319", cct: "200003", conf: 0.97, trat: "zero", motivo: "Feijão: cesta básica nacional, redução de 100%" },
  { cod: "003", cupom: "REFRIG COLA PET 2L", nome: "Refrigerante de cola (2 L)", q: 2, un: 10.99, cat: "bebidas", ncm: "22021000", cct: "000001", conf: 0.96, trat: "seletivo", motivo: "Bebida açucarada: alíquota cheia, sujeita ao Imposto Seletivo" },
  { cod: "004", cupom: "BISC RECHEADO CHOC 130G", nome: "Biscoito recheado (130 g)", q: 3, un: 3.49, cat: "alimentos", ncm: "19053100", cct: "000001", conf: 0.91, trat: "padrao", motivo: "Biscoito doce: alíquota padrão" },
  { cod: "005", cupom: "CHOCOLATE AO LEITE 90G", nome: "Chocolate ao leite (90 g)", q: 2, un: 6.99, cat: "alimentos", ncm: "18063210", cct: "000001", conf: 0.93, trat: "padrao", motivo: "Chocolate: alíquota padrão" },
  { cod: "006", cupom: "SABAO EM PO 1,6KG", nome: "Sabão em pó (1,6 kg)", q: 1, un: 22.9, cat: "limpeza", ncm: "34025000", cct: "000001", conf: 0.88, trat: "padrao", motivo: "Produto de limpeza: alíquota padrão" },
  { cod: "007", cupom: "AMACIANTE ROUPAS 2L", nome: "Amaciante de roupas (2 L)", q: 1, un: 16.9, cat: "limpeza", ncm: "38099190", cct: "000001", conf: 0.84, trat: "padrao", motivo: "Produto de limpeza: alíquota padrão" },
  { cod: "008", cupom: "ESPONJA LOUCA C/3", nome: "Esponja de louça (3 un.)", q: 1, un: 5.49, cat: "limpeza", ncm: "39249000", cct: "000001", conf: 0.72, trat: "padrao", motivo: "Utensílio doméstico: alíquota padrão" },
];

/** Chaves fictícias com DV válido: a do cupom de exemplo (NFC-e do RS) e uma NF-e de SP. */
export const CHAVE_GIRASSOL = montarChave({ uf: "43", aamm: "2612", cnpj: "00000000000000", modelo: "65", serie: 1, numero: 4512, codigo: "00004512" });
export const CHAVE_SP = montarChave({ uf: "35", aamm: "2611", cnpj: "22222222000122", modelo: "55", serie: 2, numero: 88231, codigo: "31415926" });

/** Empresas fictícias que o mock "encontra" pelo CNPJ (o backend consulta a BrasilAPI). */
export const EMPRESAS: Record<string, { nome: string; endereco: string }> = {
  "00000000000000": { nome: "Mercado Girassol", endereco: "R. das Palmeiras, 120, Centro" },
  "22222222000122": { nome: "Distribuidora Modelo Fictícia S.A.", endereco: "Av. Exemplo, 1000, São Paulo, SP" },
};

export const ALIQUOTA: Record<Regime, number> = { lucro_real: 9.25, lucro_presumido: 3.65 };
const CBS_2027 = 10.4;
const IBS_UF = 0.05;
const IBS_MUN = 0.05;

export const EXEMPLO_ID = "exemplo-girassol";

export function notaExemplo(id: string = EXEMPLO_ID, regime: Regime = "lucro_real"): NotaResultado {
  const taxaHoje = ALIQUOTA[regime] / 100;
  const itens = ITENS.map((i, k) => ({
    numero: k + 1,
    codigo: i.cod,
    descricao: i.cupom,
    quantidade: String(i.q),
    unidade: "UN",
    valor_unitario: i.un.toFixed(2),
    valor_total: r2(i.q * i.un).toFixed(2),
    ncm: null,
    classificacao: { ncm: i.ncm, c_class_trib: i.cct, cst_ibscbs: i.cct.slice(0, 3), confianca: i.conf, motivo: i.motivo, estimativa: true },
    nome: i.nome,
    categoria: i.cat,
  }));
  const impostos: ImpostoItem[] = ITENS.map((i, k) => {
    const tot = r2(i.q * i.un);
    const zero = i.trat === "zero";
    const cbs = zero ? 0 : r2(tot * (CBS_2027 / 100));
    const ibs = zero ? 0 : r2(tot * ((IBS_UF + IBS_MUN) / 100));
    return {
      numero: k + 1,
      descricao: i.cupom,
      valor: tot.toFixed(2),
      fonte_classificacao: "ia",
      ncm: i.ncm,
      c_class_trib: i.cct,
      hoje: (zero ? 0 : r2(tot * taxaHoje)).toFixed(2),
      cbs: cbs.toFixed(2),
      ibs: ibs.toFixed(2),
      imposto_seletivo: null,
      ano_2027: (zero ? 0 : r2(tot * ((CBS_2027 + IBS_UF + IBS_MUN) / 100))).toFixed(2),
      estado_calculadora: "ok",
      tratamento_2027: i.trat,
      motivo_2027: motivoMock(i.trat, i.cct),
      avisos: i.trat === "seletivo" ? ["Imposto Seletivo com alíquota ainda não definida em lei"] : [],
    };
  });
  const totalHoje = r2(impostos.reduce((s, i) => s + Number(i.hoje), 0));
  const total2027 = r2(impostos.reduce((s, i) => s + Number(i.ano_2027), 0));
  return {
    id,
    criado_em: "2026-12-14T18:43:00-03:00",
    status: "processada",
    ficticia: true,
    nota: {
      origem: "foto",
      modelo: "65",
      chave: CHAVE_GIRASSOL,
      uf: "RS",
      numero: "004512",
      serie: "001",
      forma_pagamento: "cartão de débito",
      emitente: { cnpj: "00.000.000/0000-00", nome: "Mercado Girassol", uf: "RS", endereco: "R. das Palmeiras, 120, Centro" },
      data_emissao: "2026-12-14T18:42:07-03:00",
      itens,
      total: r2(ITENS.reduce((s, i) => s + r2(i.q * i.un), 0)).toFixed(2),
      avisos: [],
    },
    impostos: {
      estimativa: true,
      premissas: {
        regime,
        aliquota_pis_cofins: ALIQUOTA[regime].toFixed(2),
        cbs_2027: CBS_2027.toFixed(2),
        ibs_uf_2027: IBS_UF.toFixed(2),
        ibs_mun_2027: IBS_MUN.toFixed(2),
        dh_fato_gerador_2027: "2027-03-10T10:00:00-03:00",
        notas: [],
      },
      itens: impostos,
      total_hoje: totalHoje.toFixed(2),
      total_2027: total2027.toFixed(2),
      diferenca: r2(total2027 - totalHoje).toFixed(2),
      itens_calculados: impostos.length,
      itens_sem_calculo: 0,
      avisos: [],
    },
  };
}

const DEZ: [number, number][] = [[2, 248.9], [4, 41.2], [7, 64.15], [9, 187.62], [11, 23.8], [14, 136.6], [16, 312.4], [18, 58.9], [20, 210.8]];
const NOV: [number, number][] = [[1, 180.4], [5, 96.3], [8, 264.9], [10, 35.7], [13, 142.8], [15, 61.2], [17, 228.6], [20, 187.9]];
const NOV_RESTO: [number, number][] = [[23, 152.3], [26, 88.4], [29, 203.1]];
const OUT: [number, number][] = [[3, 221.5], [9, 47.8], [14, 176.2], [18, 93.6], [22, 258.4], [27, 64.9], [30, 139.7]];

/** Lojas fictícias da conta demo. */
const LOJAS = ["Mercado Girassol", "Hortifruti Pé de Fruta", "Atacado Serra Azul", "Padaria Trigo Bom", "Farmácia Bem Viver", "Açougue Boi Manso", "Mercadinho da Esquina"];

const FIXAS: Record<string, NotaResumo> = {
  "2026-12-20": { id: "demo-2012", loja: "Mercado Girassol", data_emissao: "2026-12-20T10:12:00-03:00", qtd_itens: 14, total: "210.80", ficticia: true },
  "2026-12-18": { id: "demo-1812", loja: "Hortifruti Pé de Fruta", data_emissao: "2026-12-18T17:30:00-03:00", qtd_itens: 9, total: "58.90", ficticia: true },
  "2026-12-16": { id: "demo-1612", loja: "Atacado Serra Azul", data_emissao: "2026-12-16T11:05:00-03:00", qtd_itens: 31, total: "312.40", ficticia: true },
  "2026-12-14": { id: EXEMPLO_ID, loja: "Mercado Girassol", data_emissao: "2026-12-14T18:42:07-03:00", qtd_itens: 8, total: "136.60", ficticia: true },
};

function notasDoMes(ano: number, mes: number, compras: [number, number][]): NotaResumo[] {
  return compras.map(([dia, v], k) => {
    const d = `${ano}-${String(mes).padStart(2, "0")}-${String(dia).padStart(2, "0")}`;
    return (
      FIXAS[d] ?? {
        id: `demo-${d.replaceAll("-", "")}`,
        loja: LOJAS[(dia + k) % LOJAS.length],
        data_emissao: `${d}T${String(9 + ((dia * 7) % 10)).padStart(2, "0")}:${String((dia * 13) % 60).padStart(2, "0")}:00-03:00`,
        qtd_itens: Math.max(2, Math.round(v / 9)),
        total: v.toFixed(2),
        ficticia: true,
      }
    );
  });
}

/** 27 notas fictícias de outubro a dezembro de 2026, mais recente primeiro (as de dezembro batem com o gráfico). */
export const NOTAS_DEMO: NotaResumo[] = [
  ...notasDoMes(2026, 12, DEZ),
  ...notasDoMes(2026, 11, [...NOV, ...NOV_RESTO]),
  ...notasDoMes(2026, 10, OUT),
].sort((a, b) => b.data_emissao.localeCompare(a.data_emissao));

export function acumular(compras: [number, number][], ateDia: number) {
  const out: { dia: number; valor: string }[] = [];
  let s = 0;
  for (let d = 1; d <= ateDia; d++) {
    for (const [dia, v] of compras) if (dia === d) s = r2(s + v);
    out.push({ dia: d, valor: s.toFixed(2) });
  }
  return out;
}

export const GASTOS_DEMO: Gastos = {
  mes: "2026-12",
  ate_dia: 21,
  total: "1284.37",
  total_anterior_mesmo_periodo: "1197.80",
  variacao_pct: "7.2",
  notas_lidas: 9,
  imposto_federal_estimado: "71.40",
  acumulado: { atual: acumular(DEZ, 21), anterior: acumular(NOV, 21) },
  categorias: [
    { categoria: "alimentos", total: "486.20", variacao_pct: "4.1" },
    { categoria: "hortifruti", total: "198.43", variacao_pct: "-6.3" },
    { categoria: "limpeza", total: "168.74", variacao_pct: "12.8" },
    { categoria: "bebidas", total: "142.30", variacao_pct: "18.5" },
    { categoria: "higiene", total: "121.90", variacao_pct: "2.2" },
    { categoria: "padaria", total: "87.40", variacao_pct: "-3.0" },
    { categoria: "outros", total: "79.40", variacao_pct: "9.6" },
  ],
  precos: [
    { produto: "Arroz branco tipo 1 (5 kg)", categoria: "alimentos", historico: hist([24.9, 25.9, 26.49, 27.9]) },
    { produto: "Refrigerante de cola (2 L)", categoria: "bebidas", historico: hist([9.49, 9.99, 10.49, 10.99]) },
    { produto: "Feijão carioca (1 kg)", categoria: "alimentos", historico: hist([9.29, 8.99, 8.79, 8.49]) },
    { produto: "Sabão em pó (1,6 kg)", categoria: "limpeza", historico: hist([22.9, 23.9, 22.9, 22.9]) },
  ],
  ultimas_notas: NOTAS_DEMO.slice(0, 4),
  dica: {
    titulo: "Arroz e refrigerante subiram mais de 10%",
    texto: "desde setembro. Em 2027 o arroz fica sem imposto federal; o refrigerante passa a pagar Imposto Seletivo e tende a subir mais.",
  },
};

function hist(precos: number[]) {
  return precos.map((p, i) => ({ mes: `2026-${String(9 + i).padStart(2, "0")}`, preco: p.toFixed(2) }));
}
