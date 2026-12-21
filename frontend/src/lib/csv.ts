/**
 * CSV no formato que o Excel brasileiro abre direto: separador ";", decimal com vírgula, UTF-8 com BOM.
 * O CSV de notas no modo http vem pronto do backend (GET /notas.csv); aqui ele só é montado no modo mock.
 */
import type { Gastos, NotaResultado } from "@/lib/api/types";
import { itensDaNota } from "@/lib/nota";
import { CATEGORIAS, fmtData, toNum } from "@/lib/format";

type Celula = string | number | null | undefined;

const dec = (v: Celula) => (v == null || v === "" ? "" : toNum(v).toFixed(2).replace(".", ","));

function celula(v: Celula): string {
  let t = v == null ? "" : String(v);
  // proteção do Excel, igual ao backend: texto que começa com = + - @ não vira fórmula
  if (typeof v === "string" && /^[=+\-@]/.test(t) && !/^-?\d+(,\d+)?$/.test(t)) t = `'${t}`;
  return /[";\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
}

export function montarCsv(linhas: Celula[][]): Blob {
  const texto = linhas.map((l) => l.map(celula).join(";")).join("\r\n");
  return new Blob(["\uFEFF" + texto + "\r\n"], { type: "text/csv;charset=utf-8" });
}

export const CABECALHO_NOTAS = [
  "data", "loja", "cnpj", "numero", "item", "nome", "categoria", "ncm",
  "quantidade", "unidade", "valor_unitario", "valor_total", "imposto_hoje", "imposto_2027",
];

/** Uma linha por item, mesmas colunas do GET /notas.csv do backend. */
export function csvNotas(resultados: NotaResultado[]): Blob {
  const linhas: Celula[][] = [CABECALHO_NOTAS];
  const ordenadas = [...resultados].sort((a, b) => (a.nota.data_emissao ?? "").localeCompare(b.nota.data_emissao ?? ""));
  for (const r of ordenadas) {
    const n = r.nota;
    for (const i of itensDaNota(r)) {
      linhas.push([
        fmtData(n.data_emissao),
        n.emitente.nome,
        n.emitente.cnpj,
        n.numero,
        i.descricaoCupom,
        i.nome,
        CATEGORIAS[i.categoria].nome,
        i.ncm,
        String(i.qtd).replace(".", ","),
        i.unidade,
        dec(i.unitario),
        dec(i.total),
        dec(i.hoje),
        dec(i.ano2027),
      ]);
    }
  }
  return montarCsv(linhas);
}

/** Resumo do mês, categorias, curva diária e histórico de preços. */
export function csvGastos(g: Gastos): Blob {
  const L: Celula[][] = [
    ["secao", "campo", "valor", "extra"],
    ["resumo", "mes", g.mes, ""],
    ["resumo", "total_ate_o_dia", dec(g.total), `até o dia ${g.ate_dia}`],
    ["resumo", "mes_anterior_mesmo_periodo", dec(g.total_anterior_mesmo_periodo), ""],
    ["resumo", "variacao_pct", dec(g.variacao_pct), ""],
    ["resumo", "notas_lidas", g.notas_lidas, ""],
    ["resumo", "imposto_federal_estimado", dec(g.imposto_federal_estimado), ""],
  ];
  for (const c of g.categorias) L.push(["categoria", CATEGORIAS[c.categoria]?.nome ?? c.categoria, dec(c.total), `variação ${dec(c.variacao_pct)}%`]);
  // categorias + fora_dos_itens = total
  if (g.fora_dos_itens && Number(g.fora_dos_itens) !== 0) L.push(["categoria", "Frete e outros", dec(g.fora_dos_itens), "fora dos itens: frete, IPI e ST menos desconto"]);
  for (const p of g.acumulado.atual) L.push(["acumulado_dia", p.dia, dec(p.valor), ""]);
  for (const p of g.precos) for (const h of p.historico) L.push(["preco", p.produto, dec(h.preco), h.mes]);
  return montarCsv(L);
}

export function baixar(blob: Blob, nome: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
