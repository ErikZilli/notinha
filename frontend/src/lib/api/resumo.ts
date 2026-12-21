import { r2, toNum, partesData } from "@/lib/format";
import { acumular } from "./fixtures";
import type { Gastos, NotaResumo } from "./types";

/** Gastos básicos (total, curva do mês, últimas notas) só com a lista de notas. */
export function gastosDeResumos(notas: NotaResumo[], hoje: Date = new Date(), mesPedido?: string): Gastos {
  const datadas = notas.map((n) => ({ n, d: partesData(n.data_emissao) })).filter((x) => x.d);
  const ultima = datadas.map((x) => x.d!).sort((a, b) => b.ano - a.ano || b.mes - a.mes || b.dia - a.dia)[0];
  const pedido = mesPedido?.match(/^(\d{4})-(\d{2})$/);
  const ano = pedido ? +pedido[1] : (ultima?.ano ?? hoje.getFullYear());
  const mes = pedido ? +pedido[2] : (ultima?.mes ?? hoje.getMonth() + 1);
  const [anoAnt, mesAnt] = mes === 1 ? [ano - 1, 12] : [ano, mes - 1];
  const doMes = (a: number, m: number) => datadas.filter((x) => x.d!.ano === a && x.d!.mes === m);
  const atual = doMes(ano, mes);
  const anterior = doMes(anoAnt, mesAnt);
  const ateDia = hoje.getFullYear() === ano && hoje.getMonth() + 1 === mes ? hoje.getDate() : new Date(ano, mes, 0).getDate();
  const compras = (l: typeof atual) => l.map((x) => [x.d!.dia, toNum(x.n.total)] as [number, number]);
  const total = r2(atual.reduce((s, x) => s + toNum(x.n.total), 0));
  const totalAnt = r2(anterior.filter((x) => x.d!.dia <= ateDia).reduce((s, x) => s + toNum(x.n.total), 0));
  return {
    mes: `${ano}-${String(mes).padStart(2, "0")}`,
    ate_dia: ateDia,
    total: total.toFixed(2),
    total_anterior_mesmo_periodo: totalAnt.toFixed(2),
    variacao_pct: totalAnt > 0 ? r2((total / totalAnt - 1) * 100).toFixed(1) : "0",
    notas_lidas: atual.length,
    imposto_federal_estimado: "0",
    acumulado: { atual: acumular(compras(atual), ateDia), anterior: anterior.length ? acumular(compras(anterior), ateDia) : [] },
    categorias: [],
    precos: [],
    ultimas_notas: atual.map((x) => x.n).sort((a, b) => b.data_emissao.localeCompare(a.data_emissao)).slice(0, 4),
    dica: null,
  };
}
