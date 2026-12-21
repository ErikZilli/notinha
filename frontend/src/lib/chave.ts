/**
 * Chave de acesso de 44 dígitos (NF-e, NFC-e e outros DF-e).
 * Layout: cUF(2) AAMM(4) CNPJ(14) mod(2) série(3) nNF(9) tpEmis(1) cNF(8) cDV(1). Mesmo do backend.
 */
import type { ChaveInfo } from "@/lib/api/types";

export const UFS: Record<string, [string, string]> = {
  "11": ["RO", "Rondônia"], "12": ["AC", "Acre"], "13": ["AM", "Amazonas"], "14": ["RR", "Roraima"], "15": ["PA", "Pará"],
  "16": ["AP", "Amapá"], "17": ["TO", "Tocantins"], "21": ["MA", "Maranhão"], "22": ["PI", "Piauí"], "23": ["CE", "Ceará"],
  "24": ["RN", "Rio Grande do Norte"], "25": ["PB", "Paraíba"], "26": ["PE", "Pernambuco"], "27": ["AL", "Alagoas"],
  "28": ["SE", "Sergipe"], "29": ["BA", "Bahia"], "31": ["MG", "Minas Gerais"], "32": ["ES", "Espírito Santo"],
  "33": ["RJ", "Rio de Janeiro"], "35": ["SP", "São Paulo"], "41": ["PR", "Paraná"], "42": ["SC", "Santa Catarina"],
  "43": ["RS", "Rio Grande do Sul"], "50": ["MS", "Mato Grosso do Sul"], "51": ["MT", "Mato Grosso"], "52": ["GO", "Goiás"],
  "53": ["DF", "Distrito Federal"],
};

export const TIPOS: Record<string, string> = { "55": "NF-e", "65": "NFC-e", "57": "CT-e", "67": "CT-e OS", "58": "MDF-e", "59": "CF-e SAT" };

export const PARTES = [
  { chave: "uf", nome: "UF", ini: 0, fim: 2 },
  { chave: "aamm", nome: "Ano e mês", ini: 2, fim: 6 },
  { chave: "cnpj", nome: "CNPJ", ini: 6, fim: 20 },
  { chave: "modelo", nome: "Modelo", ini: 20, fim: 22 },
  { chave: "serie", nome: "Série", ini: 22, fim: 25 },
  { chave: "numero", nome: "Número", ini: 25, fim: 34 },
  { chave: "emissao", nome: "Emissão", ini: 34, fim: 35 },
  { chave: "codigo", nome: "Código", ini: 35, fim: 43 },
  { chave: "dv", nome: "DV", ini: 43, fim: 44 },
] as const;

export const soDigitos = (s: string) => s.replace(/\D/g, "").slice(0, 44);

/** "43261200..." vira "4326 1200 ..." */
export const mascarar = (s: string) => soDigitos(s).replace(/(\d{4})(?=\d)/g, "$1 ");

/** Dígito verificador módulo 11 com pesos 2 a 9 da direita para a esquerda. */
export function calcularDv(primeiros43: string): string {
  let soma = 0;
  let peso = 2;
  for (let i = primeiros43.length - 1; i >= 0; i--) {
    soma += Number(primeiros43[i]) * peso;
    peso = peso === 9 ? 2 : peso + 1;
  }
  const resto = soma % 11;
  return String(resto < 2 ? 0 : 11 - resto);
}

export function dvConfere(chave: string): boolean {
  const c = soDigitos(chave);
  return c.length === 44 && calcularDv(c.slice(0, 43)) === c[43];
}

export function decodificar(chave: string): ChaveInfo | null {
  const c = soDigitos(chave);
  if (c.length !== 44) return null;
  return {
    chave: c,
    codigo_uf: c.slice(0, 2),
    uf: UFS[c.slice(0, 2)]?.[0] ?? null,
    ano_mes: `20${c.slice(2, 4)}-${c.slice(4, 6)}`,
    cnpj: c.slice(6, 20),
    modelo: c.slice(20, 22),
    tipo_documento: TIPOS[c.slice(20, 22)] ?? `modelo ${c.slice(20, 22)}`,
    serie: String(Number(c.slice(22, 25))),
    numero: String(Number(c.slice(25, 34))),
    tipo_emissao: c[34],
    codigo_numerico: c.slice(35, 43),
    dv: c[43],
    dv_valido: calcularDv(c.slice(0, 43)) === c[43],
  };
}

/** Monta uma chave válida (DV calculado). Usado nos dados fictícios e nos testes. */
export function montarChave(p: { uf: string; aamm: string; cnpj: string; modelo: string; serie: number; numero: number; codigo: string }): string {
  const base = `${p.uf}${p.aamm}${p.cnpj}${p.modelo}${String(p.serie).padStart(3, "0")}${String(p.numero).padStart(9, "0")}1${p.codigo.padStart(8, "0")}`;
  return base + calcularDv(base);
}

export function fmtCnpj(c: string): string {
  const d = c.replace(/\D/g, "");
  return d.length === 14 ? `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}` : c;
}
