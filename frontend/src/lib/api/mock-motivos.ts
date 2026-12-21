/** Motivos do tratamento de 2027 no modo mock, com os mesmos códigos e textos do backend (app/impostos/motivos.py). */
import type { MotivoTratamento, Tratamento2027 } from "./types";

export const MOTIVOS: Record<string, MotivoTratamento> = {
  exportacao_imune: { codigo: "exportacao_imune", rotulo: "exportação, imune", detalhe: "Venda para o exterior: imune a CBS e IBS." },
  cesta_basica: { codigo: "cesta_basica", rotulo: "cesta básica", detalhe: "Produto da Cesta Básica Nacional (Anexo I): CBS e IBS zerados." },
  hortifruti: { codigo: "hortifruti", rotulo: "hortifrúti e ovos", detalhe: "Hortícolas, frutas e ovos (Anexo XV): CBS e IBS zerados." },
  seletivo: { codigo: "seletivo", rotulo: "Imposto Seletivo", detalhe: "Produto sujeito ao Imposto Seletivo, além de CBS e IBS." },
  aliquota_zero: { codigo: "aliquota_zero", rotulo: "alíquota zero", detalhe: "CBS e IBS com alíquota zero." },
  padrao: { codigo: "padrao", rotulo: "alíquota cheia", detalhe: "CBS e IBS com alíquota cheia." },
};

const POR_CCT: Record<string, string> = { "200003": "cesta_basica", "200014": "hortifruti" };

/** cClassTrib vence a alíquota: zero sem cClassTrib conhecido é só "alíquota zero", nunca cesta básica. */
export function motivoMock(trat: Tratamento2027 | null, cct?: string | null, exportacao = false): MotivoTratamento | null {
  if (trat === null) return null;
  if (exportacao) return MOTIVOS.exportacao_imune;
  if (trat === "seletivo") return MOTIVOS.seletivo;
  if (cct && POR_CCT[cct]) return MOTIVOS[POR_CCT[cct]];
  if (trat === "zero") return MOTIVOS.aliquota_zero;
  return MOTIVOS.padrao;
}
