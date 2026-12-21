import type { Categoria, FonteClassificacao, ImpostoItem, MotivoTratamento, NotaResultado, OrigemNota, Tratamento2027 } from "@/lib/api/types";
import { CATEGORIAS, fmtData, nomeProduto, partesData, toNum } from "@/lib/format";

/** Item pronto para as telas: junta Item e ImpostoItem pelo campo `numero`. */
export interface ItemVista {
  numero: number;
  codigo: string;
  descricaoCupom: string;
  nome: string;
  categoria: Categoria;
  qtd: number;
  unidade: string;
  unitario: number;
  total: number;
  ncm: string | null;
  /** de onde veio a classificação (NCM) */
  fonte: FonteClassificacao;
  /** "Corrigido por você em outra nota." quando veio de uma regra da conta */
  motivo: string | null;
  /** 0 a 100, só quando a IA estimou */
  confianca: number | null;
  tratamento: Tratamento2027 | null;
  /** por que paga (ou não) em 2027, vindo do backend: o selo usa isto, nunca a alíquota */
  motivo2027: MotivoTratamento | null;
  hoje: number | null;
  ano2027: number | null;
  avisos: string[];
}

export function itensDaNota(r: NotaResultado): ItemVista[] {
  const imp = new Map<number, ImpostoItem>((r.impostos?.itens ?? []).map((i) => [i.numero, i]));
  return r.nota.itens.map((it) => {
    const t = imp.get(it.numero);
    const qtd = toNum(it.quantidade) || 1;
    const total = toNum(it.valor_total);
    const unit = it.valor_unitario != null ? toNum(it.valor_unitario) : total / qtd;
    const fonte: FonteClassificacao = t?.fonte_classificacao ?? it.classificacao?.fonte ?? (it.classificacao && !it.ncm ? "ia" : "nota");
    return {
      numero: it.numero,
      codigo: it.codigo ?? String(it.numero).padStart(3, "0"),
      descricaoCupom: it.descricao,
      nome: nomeProduto(it.nome?.trim() || it.descricao),
      categoria: it.categoria ?? "outros",
      qtd,
      unidade: it.unidade || "UN",
      unitario: unit,
      total,
      ncm: it.classificacao?.ncm ?? it.ncm ?? t?.ncm ?? null,
      fonte,
      motivo: it.classificacao?.motivo ?? null,
      confianca: fonte === "ia" && it.classificacao ? Math.round(it.classificacao.confianca * 100) : null,
      tratamento: t?.tratamento_2027 ?? null,
      motivo2027: t?.motivo_2027 ?? null,
      hoje: t?.hoje != null ? toNum(t.hoje) : null,
      ano2027: t?.ano_2027 != null ? toNum(t.ano_2027) : null,
      avisos: t?.avisos ?? [],
    };
  });
}

export function totalDaNota(r: NotaResultado, itens: ItemVista[]): number {
  return r.nota.total != null ? toNum(r.nota.total) : itens.reduce((s, i) => s + i.total, 0);
}

export function porCategoria(itens: ItemVista[]) {
  const m = new Map<Categoria, number>();
  for (const i of itens) m.set(i.categoria, (m.get(i.categoria) ?? 0) + i.total);
  return [...m].sort((a, b) => b[1] - a[1]);
}

export const ORIGEM: Record<string, string> = { foto: "foto do cupom", xml: "XML", qr: "link do QR" };

export function tipoNota(r: NotaResultado) {
  return r.nota.modelo === "55" ? "NF-e" : r.nota.modelo === "nfse" ? "NFS-e" : "NFC-e";
}

/** "14/12/2026, 18:42 · NFC-e 004512 · cartão de débito" */
export function linhaNota(r: NotaResultado) {
  const p = partesData(r.nota.data_emissao);
  const partes = [
    p ? `${fmtData(r.nota.data_emissao)}${p.hora ? `, ${p.hora}:${p.min}` : ""}` : null,
    `${tipoNota(r)}${r.nota.numero ? ` ${r.nota.numero}` : ""}`,
    r.nota.forma_pagamento ?? null,
  ];
  return partes.filter(Boolean).join(" · ");
}

/** Primeira palavra dos nomes, sem repetir: "Arroz e feijão". */
export function juntarNomes(itens: ItemVista[]) {
  // "[TB2001210] FORNO LINHA..." vira "forno": o código do produto entre colchetes não é nome
  const palavras = [...new Set(itens.map((i) => i.nome.replace(/^\s*\[[^\]]*\]\s*/, "").split(/[\s,]+/)[0].toLowerCase()))];
  if (palavras.length === 0) return "";
  const lista = palavras.length > 1 ? `${palavras.slice(0, -1).join(", ")} e ${palavras[palavras.length - 1]}` : palavras[0];
  return lista[0].toUpperCase() + lista.slice(1);
}

/** Selo de origem: exemplo público vence; "loja fictícia" só para o que nós inventamos. */
export function seloOrigem(n: { origem?: OrigemNota; ficticia: boolean }): string | null {
  if (n.origem === "exemplo_publico") return "exemplo público";
  if (n.origem === "ficticia" || (n.origem === undefined && n.ficticia)) return "loja fictícia";
  return null;
}

export const nomeCategoria = (c: Categoria) => CATEGORIAS[c].nome;

export const SELO_FONTE: Record<FonteClassificacao, string> = {
  nota: "da nota",
  tabela: "pela tabela oficial",
  ia: "estimativa da IA",
  usuario: "corrigido por você",
  padrao: "regra padrão",
};
