import type { Categoria, Decimal } from "@/lib/api/types";

export function toNum(v: Decimal | null | undefined): number {
  if (v === null || v === undefined) return 0;
  const n = typeof v === "number" ? v : Number.parseFloat(v);
  return Number.isFinite(n) ? n : 0;
}

export const r2 = (n: number) => Math.round(n * 100) / 100;

export const num = (n: number) => n.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const brl = (n: number) => `R$ ${num(n)}`;

export const pct = (n: number, casas = 1) =>
  `${n.toLocaleString("pt-BR", { minimumFractionDigits: 0, maximumFractionDigits: casas })}%`;

/** "10063021" vira "1006.30.21" */
export function fmtNcm(ncm: string | null | undefined): string {
  if (!ncm) return "sem NCM";
  const d = ncm.replace(/\D/g, "");
  return d.length === 8 ? `${d.slice(0, 4)}.${d.slice(4, 6)}.${d.slice(6)}` : ncm;
}

/** Quantidade sem zeros sobrando: "2.000" vira "2", "1.165" vira "1,165". */
export function fmtQtd(v: Decimal): string {
  return toNum(v).toLocaleString("pt-BR", { maximumFractionDigits: 3 });
}

const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
const MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

export const nomeMes = (m: number) => MESES[m - 1] ?? "";
export const mesCurto = (m: number) => MESES_CURTOS[m - 1] ?? "";

/** Lê data e hora como estão no ISO (horário da loja), sem converter fuso. */
export function partesData(iso: string | null | undefined) {
  const m = iso?.match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::(\d{2}))?)?/);
  if (!m) return null;
  return { ano: +m[1], mes: +m[2], dia: +m[3], hora: m[4] ?? "", min: m[5] ?? "", seg: m[6] ?? "" };
}

export function fmtData(iso: string | null | undefined): string {
  const p = partesData(iso);
  if (!p) return "";
  return `${String(p.dia).padStart(2, "0")}/${String(p.mes).padStart(2, "0")}/${p.ano}`;
}

export const CATEGORIAS: Record<Categoria, { nome: string; cor: string; icone: string }> = {
  alimentos: { nome: "Alimentos", cor: "var(--c-alim)", icone: "c-alim" },
  bebidas: { nome: "Bebidas", cor: "var(--c-beb)", icone: "c-beb" },
  limpeza: { nome: "Limpeza", cor: "var(--c-limp)", icone: "c-limp" },
  higiene: { nome: "Higiene", cor: "var(--c-hig)", icone: "c-hig" },
  hortifruti: { nome: "Hortifruti", cor: "var(--c-hort)", icone: "c-hort" },
  padaria: { nome: "Padaria", cor: "var(--c-pad)", icone: "c-pad" },
  outros: { nome: "Outros", cor: "var(--c-out)", icone: "c-out" },
};

/** Troca "2026-10" (ano-mês cru) por "out/2026" num texto livre, como o da dica da IA. */
export function mesesNoTexto(texto: string): string {
  return texto.replace(/\b(\d{4})-(0[1-9]|1[0-2])\b(?!-\d)/g, (_, a: string, m: string) => `${mesCurto(Number(m))}/${a}`);
}

/**
 * Embalagem entre parênteses: "Arroz branco tipo 1, 5 kg" vira "Arroz branco tipo 1 (5 kg)",
 * para não ler como 1,5 kg. Nomes já no padrão ficam como estão.
 */
export function nomeProduto(nome: string): string {
  return nome.trim().replace(/,\s*(\d+(?:[.,]\d+)?\s*(?:kg|g|mg|l|ml|un\.?|unid\.?|m|cm|pç|pc)\.?)\s*$/i, " ($1)");
}
