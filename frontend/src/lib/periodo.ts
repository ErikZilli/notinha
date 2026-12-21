/** Datas no fuso de São Paulo, como o backend filtra (AAAA-MM-DD, inclusivas). */

export type Periodo = "tudo" | "mes" | "mes-passado" | "90" | "livre";

export const PERIODOS: { id: Periodo; nome: string }[] = [
  { id: "tudo", nome: "Tudo" },
  { id: "mes", nome: "Este mês" },
  { id: "mes-passado", nome: "Mês passado" },
  { id: "90", nome: "90 dias" },
  { id: "livre", nome: "Escolher datas" },
];

/** hoje em São Paulo, "2026-12-21" */
export function hojeSp(agora: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" }).format(agora);
}

const p2 = (n: number) => String(n).padStart(2, "0");
const ultimoDia = (ano: number, mes: number) => new Date(Date.UTC(ano, mes, 0)).getUTCDate();

/** soma meses a "AAAA-MM" */
export function somarMes(mes: string, n: number): string {
  const [a, m] = mes.split("-").map(Number);
  const t = a * 12 + (m - 1) + n;
  return `${Math.floor(t / 12)}-${p2((t % 12) + 1)}`;
}

export function periodo(p: Periodo, hoje: string): { de?: string; ate?: string } {
  const [a, m] = hoje.split("-").map(Number);
  if (p === "mes") return { de: `${a}-${p2(m)}-01`, ate: hoje };
  if (p === "mes-passado") {
    const [pa, pm] = somarMes(`${a}-${p2(m)}`, -1).split("-").map(Number);
    return { de: `${pa}-${p2(pm)}-01`, ate: `${pa}-${p2(pm)}-${p2(ultimoDia(pa, pm))}` };
  }
  if (p === "90") {
    const d = new Date(`${hoje}T12:00:00Z`);
    d.setUTCDate(d.getUTCDate() - 89);
    return { de: d.toISOString().slice(0, 10), ate: hoje };
  }
  return {};
}
