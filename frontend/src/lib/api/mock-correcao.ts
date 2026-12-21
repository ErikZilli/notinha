/**
 * Correção de item no modo mock: mesmo efeito do PATCH /notas/{id}/itens/{n} do backend.
 * Vale para a nota e vira regra da conta: a próxima nota com a mesma descrição já chega corrigida.
 */
import { motivoMock } from "./mock-motivos";
import { r2 } from "@/lib/format";
import { ALIQUOTA } from "./fixtures";
import type { CorrecaoItem, ImpostoItem, NotaResultado, Tratamento2027 } from "./types";

export interface CorrecaoGuardada extends CorrecaoItem {
  /** veio de uma regra aprendida em outra nota */
  de_regra?: boolean;
}

/** igual ao backend: descrição do cupom sem acento, maiúscula e espaço repetido */
export const chaveRegra = (descricao: string) =>
  descricao.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

// cesta básica nacional (redução de 100%) por prefixo de NCM, recorte do mock
const CESTA = ["1006", "0713", "0401", "0402", "1101", "1102", "1901", "0201", "0202", "0207", "0302", "0303", "0304", "0405", "1507", "1517", "1701", "0901", "0702", "0703", "0709", "0803", "0805", "0806", "0808"];

function tratamentoDoNcm(ncm: string): Tratamento2027 {
  if (CESTA.some((p) => ncm.startsWith(p))) return "zero";
  if (ncm.startsWith("2202") || ncm.startsWith("2203") || ncm.startsWith("2208") || ncm.startsWith("2402")) return "seletivo";
  return "padrao";
}

export function aplicarCorrecoes(r: NotaResultado, correcoes: Record<number, CorrecaoGuardada> | undefined): NotaResultado {
  if (!correcoes || !Object.keys(correcoes).length) return r;
  const regime = r.impostos?.premissas.regime ?? "lucro_real";
  const taxaHoje = ALIQUOTA[regime] / 100;
  const itens = r.nota.itens.map((it) => {
    const c = correcoes[it.numero];
    if (!c) return it;
    const ncm = c.ncm ?? it.classificacao?.ncm ?? it.ncm ?? null;
    return {
      ...it,
      nome: c.nome ?? it.nome,
      categoria: c.categoria ?? it.categoria,
      classificacao: ncm
        ? {
            ...(it.classificacao ?? { c_class_trib: "000001", cst_ibscbs: "000" }),
            ncm,
            fonte: "usuario" as const,
            confianca: 1,
            estimativa: false,
            motivo: c.de_regra ? "Corrigido por você em outra nota." : "Corrigido por você.",
          }
        : it.classificacao,
    };
  });
  const impostos = r.impostos && {
    ...r.impostos,
    itens: r.impostos.itens.map((t): ImpostoItem => {
      const c = correcoes[t.numero];
      if (!c) return t;
      if (!c.ncm) return { ...t, fonte_classificacao: "usuario" };
      const trat = tratamentoDoNcm(c.ncm);
      const v = Number(t.valor);
      const zero = trat === "zero";
      return {
        ...t,
        ncm: c.ncm,
        fonte_classificacao: "usuario",
        tratamento_2027: trat,
        motivo_2027: motivoMock(trat, trat === "zero" ? "200003" : null),
        hoje: (zero ? 0 : r2(v * taxaHoje)).toFixed(2),
        cbs: (zero ? 0 : r2(v * 0.104)).toFixed(2),
        ibs: (zero ? 0 : r2(v * 0.001)).toFixed(2),
        ano_2027: (zero ? 0 : r2(v * 0.105)).toFixed(2),
        avisos: trat === "seletivo" ? ["Imposto Seletivo com alíquota ainda não definida em lei"] : [],
      };
    }),
  };
  if (impostos) {
    const calc = impostos.itens.filter((i) => i.hoje != null);
    const hoje = r2(calc.reduce((s, i) => s + Number(i.hoje), 0));
    const a27 = r2(calc.reduce((s, i) => s + Number(i.ano_2027), 0));
    impostos.total_hoje = hoje.toFixed(2);
    impostos.total_2027 = a27.toFixed(2);
    impostos.diferenca = r2(a27 - hoje).toFixed(2);
  }
  return { ...r, nota: { ...r.nota, itens }, impostos };
}
