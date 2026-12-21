/**
 * Exemplos públicos no modo mock: itens transcritos dos XMLs públicos (scripts/gerar_exemplos.py).
 * O imposto aqui é uma estimativa simples do mock; no modo http quem calcula é o backend.
 */
import { r2 } from "@/lib/format";
import dados from "./exemplos-publicos.json";
import { ALIQUOTA } from "./fixtures";
import { motivoMock } from "./mock-motivos";
import type { Categoria, ComposicaoTotal, ExemploPublico, ImpostoItem, Item, NotaResultado, Regime, Tratamento2027 } from "./types";

interface ItemBruto {
  descricao: string;
  ncm: string | null;
  cfop: string | null;
  quantidade: string;
  unidade: string;
  valor_unitario: string;
  valor_total: string;
}
interface ExemploBruto extends ExemploPublico {
  composicao_total: ComposicaoTotal | null;
  cnpj: string | null;
  data_emissao: string | null;
  chave: string | null;
  numero: string | null;
  serie: string | null;
  homologacao: boolean;
  itens: ItemBruto[];
}

const EXEMPLOS = dados as ExemploBruto[];

export const listaExemplos = (): ExemploPublico[] =>
  EXEMPLOS.map(({ id, tipo, titulo, emitente, uf, fonte, fonte_url, destaque, qtd_itens, total }) => ({
    id, tipo, titulo, emitente, uf, fonte, fonte_url, destaque, qtd_itens, total, formato: "xml" as const,
  }));

const CESTA = ["1006", "0713", "0401", "0402", "1101", "0803"];

function categoria(ncm: string | null): Categoria {
  const c = ncm?.slice(0, 2) ?? "";
  if (["07", "08"].includes(c)) return "hortifruti";
  if (["22"].includes(c)) return "bebidas";
  if (["02", "04", "09", "10", "11", "15", "16", "17", "18", "19", "20", "21"].includes(c)) return "alimentos";
  if (["33"].includes(c)) return "higiene";
  if (["34", "38"].includes(c)) return "limpeza";
  return "outros";
}

/** "QUINOA 100G (2X50G)" vira "Quinoa 100g (2x50g)" */
function nomeLegivel(d: string): string {
  const t = d.replace(/^\[[^\]]+\]\s*/, "").toLowerCase().replace(/(\d)\s*(g|kg|ml|l)\b/g, "$1$2");
  return t.charAt(0).toUpperCase() + t.slice(1);
}

export function lerExemploMock(id: string, regime: Regime = "lucro_real"): NotaResultado | null {
  const e = EXEMPLOS.find((x) => x.id === id);
  if (!e) return null;
  const taxa = ALIQUOTA[regime] / 100;
  const itens: Item[] = e.itens.map((i, k) => ({
    numero: k + 1,
    descricao: i.descricao,
    quantidade: i.quantidade,
    unidade: i.unidade,
    valor_unitario: i.valor_unitario,
    valor_total: i.valor_total,
    ncm: i.ncm,
    nome: nomeLegivel(i.descricao),
    categoria: categoria(i.ncm),
  }));
  const impostos: ImpostoItem[] = e.itens.map((i, k) => {
    const v = Number(i.valor_total);
    // como o backend: exportação entra na conta com zero hoje e em 2027, com o motivo
    const exportacao = i.cfop?.startsWith("7") ?? false;
    const cesta = CESTA.includes(i.ncm?.slice(0, 4) ?? "");
    const trat: Tratamento2027 = exportacao || cesta ? "zero" : "padrao";
    const zero = trat === "zero";
    const motivo = motivoMock(trat, cesta ? "200003" : null, exportacao);
    return {
      numero: k + 1,
      descricao: i.descricao,
      valor: i.valor_total,
      fonte_classificacao: "tabela",
      ncm: i.ncm,
      tratamento_2027: trat,
      motivo_2027: motivo,
      fonte_hoje: exportacao ? "nota" : "premissa",
      hoje: (exportacao ? 0 : cesta ? 0 : r2(v * taxa)).toFixed(2),
      cbs: (zero ? 0 : r2(v * 0.104)).toFixed(2),
      ibs: (zero ? 0 : r2(v * 0.001)).toFixed(2),
      ano_2027: (zero ? 0 : r2(v * 0.105)).toFixed(2),
      avisos: [],
    };
  });
  const calc = impostos.filter((i) => i.hoje != null);
  const hoje = r2(calc.reduce((s, i) => s + Number(i.hoje), 0));
  const a27 = r2(calc.reduce((s, i) => s + Number(i.ano_2027), 0));
  const semCalculo = impostos.length - calc.length;
  const exportacao = e.itens.every((i) => i.cfop?.startsWith("7"));
  const semImposto = calc.length > 0 && hoje === 0 && a27 === 0;
  return {
    id: null,
    criado_em: new Date().toISOString(),
    status: "processada",
    ficticia: false,
    origem: "exemplo_publico",
    exemplo_publico: e.id,
    nota: {
      origem: "xml",
      modelo: "55",
      chave: e.chave,
      uf: e.uf ?? null,
      numero: e.numero,
      serie: e.serie,
      emitente: { cnpj: e.cnpj, nome: e.emitente, uf: e.uf ?? null },
      data_emissao: e.data_emissao,
      itens,
      total: e.total ?? null,
      soma_itens: r2(e.itens.reduce((t, i) => t + Number(i.valor_total), 0)).toFixed(2),
      composicao_total: e.composicao_total,
      avisos: [`Exemplo público: ${e.fonte}.`],
    },
    impostos: {
      estimativa: true,
      premissas: {
        regime,
        aliquota_pis_cofins: ALIQUOTA[regime].toFixed(2),
        cbs_2027: "10.40",
        ibs_uf_2027: "0.05",
        ibs_mun_2027: "0.05",
        dh_fato_gerador_2027: "2027-03-10T10:00:00-03:00",
        notas: [],
      },
      itens: impostos,
      total_hoje: hoje.toFixed(2),
      total_2027: a27.toFixed(2),
      diferenca: r2(a27 - hoje).toFixed(2),
      itens_calculados: calc.length,
      itens_sem_calculo: semCalculo,
      motivo_sem_imposto: !semImposto
        ? null
        : exportacao
          ? "Exportação: imune a PIS/Cofins hoje e a CBS/IBS em 2027."
          : "Sem imposto federal sobre consumo hoje e em 2027: itens com alíquota zero, isenção ou imunidade.",
      avisos: [],
    },
  };
}
