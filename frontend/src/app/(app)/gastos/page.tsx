"use client";

import { seloOrigem } from "@/lib/nota";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { CatIcon, Icon } from "@/components/Icons";
import { api, ApiError, type Gastos } from "@/lib/api";
import { CATEGORIAS, brl, mesCurto, mesesNoTexto, nomeMes, nomeProduto, num, partesData, pct, r2, toNum } from "@/lib/format";
import { baixar, csvGastos } from "@/lib/csv";
import { somarMes } from "@/lib/periodo";
import { useSessao } from "@/lib/sessao";

export default function MeusGastos() {
  const sessao = useSessao();
  const token = sessao?.token;
  // null: o mês que o servidor escolher (o atual)
  const [mes, setMes] = useState<string | null>(null);
  const [res, setRes] = useState<{ pedido: string | null; g: Gastos } | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [tentativa, setTentativa] = useState(0);
  const [mesAtual, setMesAtual] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    let vivo = true;
    api
      .gastos(token, mes ?? undefined)
      .then((g) => {
        if (!vivo) return;
        setRes({ pedido: mes, g });
        setErro(null);
        if (mes === null) setMesAtual(g.mes);
      })
      .catch((e: unknown) => vivo && setErro(e instanceof ApiError ? (e.status === 0 ? "Sem conexão com o servidor." : e.message) : "Não consegui carregar seus gastos."));
    return () => {
      vivo = false;
    };
  }, [token, mes, tentativa]);

  if (erro) {
    return (
      <section className="screen" aria-label="Meus gastos">
        <div className="alert" role="alert">
          <Icon id="i-alert" size={17} />
          <span>{erro}</span>
          <button type="button" className="kp-ghost" onClick={() => setTentativa((t) => t + 1)}>
            Tentar de novo
          </button>
        </div>
      </section>
    );
  }
  if (!res) return <section className="screen" aria-label="Meus gastos" aria-busy="true" />;
  const g = res.g;
  const carregando = res.pedido !== mes;
  // o primeiro mês que o servidor devolve é o atual: limite do "próximo mês"
  const nav = <Cabecalho g={g} ultimo={mesAtual ?? g.mes} carregando={carregando} aoMudar={setMes} />;
  if (g.notas_lidas === 0) {
    return (
      <section className="screen" aria-label="Meus gastos" aria-busy={carregando}>
        {nav}
        <div className="card empty">
          <h2>{mes ? `Nenhuma nota em ${nomeMes(Number(g.mes.slice(5)))} de ${g.mes.slice(0, 4)}` : "Seus gastos aparecem aqui"}</h2>
          <p>{mes ? "Escolha outro mês ou leia uma nota deste período." : "Leia a primeira nota do mês para ver total, categorias e variação de preço."}</p>
          <Link className="btn btn-primary" href="/ler">
            <Icon id="i-scan" size={17} />
            Ler nota
          </Link>
        </div>
      </section>
    );
  }
  return <Painel g={g} cabecalho={nav} carregando={carregando} />;
}

function Cabecalho({ g, ultimo, carregando, aoMudar }: { g: Gastos; ultimo: string; carregando: boolean; aoMudar: (mes: string) => void }) {
  const [ano, mes] = g.mes.split("-").map(Number);
  return (
    <div className="ph">
      <div>
        <div className="kick">Meus gastos</div>
        <h1>
          {nomeMes(mes)[0].toUpperCase() + nomeMes(mes).slice(1)} de {ano}
        </h1>
        <p>
          {g.notas_lidas
            ? `Do dia 1 ao dia ${g.ate_dia}, em ${g.notas_lidas} ${g.notas_lidas === 1 ? "nota lida" : "notas lidas"}.`
            : "Nenhuma nota lida neste mês."}
        </p>
      </div>
      <div className="ph-acts">
        <div className="mes-nav" role="group" aria-label="Mês">
          <button type="button" className="icon-btn" onClick={() => aoMudar(somarMes(g.mes, -1))} disabled={carregando} aria-label="Mês anterior">
            <Icon id="i-chev-l" size={18} />
          </button>
          <b aria-live="polite">{carregando ? <span className="spin" /> : `${mesCurto(mes)}/${ano}`}</b>
          <button type="button" className="icon-btn" onClick={() => aoMudar(somarMes(g.mes, 1))} disabled={carregando || g.mes >= ultimo} aria-label="Próximo mês">
            <Icon id="i-chev-r" size={18} />
          </button>
        </div>
        <button type="button" className="btn btn-ghost" disabled={!g.notas_lidas} onClick={() => baixar(csvGastos(g), `notinha-gastos-${g.mes}.csv`)}>
          <Icon id="i-download" size={17} />
          Exportar CSV
        </button>
      </div>
    </div>
  );
}

function Painel({ g, cabecalho, carregando }: { g: Gastos; cabecalho: React.ReactNode; carregando: boolean }) {
  const mes = Number(g.mes.slice(5));
  const mesAnterior = nomeMes(mes === 1 ? 12 : mes - 1);
  const total = toNum(g.total);
  const anterior = toNum(g.total_anterior_mesmo_periodo);
  const variacao = toNum(g.variacao_pct);
  const [inteiro, centavos] = num(total).split(",");
  const cats = [...g.categorias].sort((a, b) => toNum(b.total) - toNum(a.total));
  const maior = cats[0];
  const precosRef = useRef<HTMLDivElement>(null);

  return (
    <section className="screen" aria-label="Meus gastos" aria-busy={carregando}>
      {cabecalho}

      <div className="g-top">
        <div className="card">
          <div className="hero-row">
            <div className="hero-t">
              <span>Gasto no mês até agora</span>
              <b>
                R$ {inteiro}
                <small>,{centavos}</small>
              </b>
              {anterior > 0 && (
                <>
                  <span className={`delta ${variacao > 0 ? "up" : variacao < 0 ? "down" : "flat"}`}>
                    {variacao > 0 ? "▲" : variacao < 0 ? "▼" : "="} {pct(Math.abs(variacao))} vs {mesAnterior}
                  </span>
                  <span style={{ marginLeft: 6 }}>mesmo período: {brl(anterior)}</span>
                </>
              )}
            </div>
            <div className="lg">
              <span>
                <i style={{ background: "var(--primary)" }} />
                {nomeMes(mes)[0].toUpperCase() + nomeMes(mes).slice(1)}
              </span>
              {g.acumulado.anterior.length > 0 && (
                <span>
                  <i style={{ background: "#b9c0d4" }} />
                  {mesAnterior[0].toUpperCase() + mesAnterior.slice(1)}
                </span>
              )}
            </div>
          </div>
          <Grafico g={g} mes={mes} />
        </div>

        <div className="card ai">
          <div className="ai-h">
            <div className="ai-av">
              <Icon id="i-spark" />
            </div>
            Dica da semana
          </div>
          <div className="bubble">
            {g.dica ? (
              <>
                <b>{mesesNoTexto(g.dica.titulo)}</b> {mesesNoTexto(g.dica.texto)}
              </>
            ) : (
              "Leia mais algumas notas e eu aponto o que subiu, o que baixou e o que muda com a reforma."
            )}
          </div>
          {g.precos.length > 0 && (
            <div className="ai-acts">
              <button
                type="button"
                onClick={() => {
                  precosRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
                  precosRef.current?.focus({ preventScroll: true });
                }}
              >
                Ver o histórico de preços
              </button>
            </div>
          )}
          <div className="mini">
            {maior && (
              <div>
                <span>Maior gasto</span>
                <b>
                  {CATEGORIAS[maior.categoria].nome}, {brl(toNum(maior.total))}
                </b>
              </div>
            )}
            <div>
              <span>Notas lidas no mês</span>
              <b>{g.notas_lidas}</b>
            </div>
            <div>
              <span>Imposto federal estimado</span>
              <b>{brl(toNum(g.imposto_federal_estimado))}</b>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-t">
          <h2>Por categoria</h2>
          <span className="s">anel = parte do total do mês</span>
        </div>
        {g.categorias.length ? <Aneis g={g} total={total} /> : <p className="tax-na">As notas deste mês não trouxeram itens com categoria.</p>}
      </div>

      <div className="g-bot">
        <div className="card" ref={precosRef} tabIndex={-1} aria-label="Preço do mesmo produto">
          <div className="card-t">
            <h2>Preço do mesmo produto</h2>
            <span className="s">{faixaMeses(g)}, nas suas compras</span>
          </div>
          {g.precos.length ? <Precos g={g} /> : <p className="tax-na">Leia o mesmo produto em notas diferentes para comparar o preço.</p>}
        </div>
        <div className="card">
          <div className="card-t">
            <h2>Últimas notas</h2>
            <Link href="/notas" className="s ver-todas">
              ver todas
            </Link>
          </div>
          <div className="notes">
            {g.ultimas_notas.map((n) => {
              const d = partesData(n.data_emissao);
              return (
                <div className="note" key={n.id}>
                  <div className="d">
                    <b>{d?.dia ?? ""}</b>
                    <span>{d ? mesCurto(d.mes) : ""}</span>
                  </div>
                  <div>
                    <strong>{n.loja}</strong>
                    <small>
                      {n.qtd_itens} itens{seloOrigem(n) ? ` · ${seloOrigem(n)}` : ""}
                    </small>
                  </div>
                  <div className="v">{brl(toNum(n.total))}</div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <p className="disclaimer">Projeto de portfólio. Lojas, cupons e valores de exemplo são fictícios. Impostos são estimativas.</p>
    </section>
  );
}

function faixaMeses(g: Gastos) {
  const h = g.precos[0]?.historico ?? [];
  if (h.length < 2) return "por mês";
  const m = (s: string) => mesCurto(Number(s.split("-")[1]));
  return `${m(h[0].mes)} a ${m(h[h.length - 1].mes)}`;
}

/** Menor passo "redondo" que cobre o máximo em 4 faixas (1284 vira 350, eixo até 1.400). */
function passoEixo(max: number) {
  const base = [1, 1.5, 2, 2.5, 3.5, 5, 7.5];
  for (let e = 1; e < 7; e++) for (const b of base) if (b * 10 ** e * 4 >= max) return b * 10 ** e;
  return 10 ** 7;
}

function Grafico({ g, mes }: { g: Gastos; mes: number }) {
  const W = 720;
  const H = 230;
  const P = { l: 46, r: 16, t: 16, b: 26 };
  const atual = g.acumulado.atual.map((p) => [p.dia, toNum(p.valor)] as const);
  const anterior = g.acumulado.anterior.map((p) => [p.dia, toNum(p.valor)] as const);
  const passo = passoEixo(Math.max(1, ...atual.map((p) => p[1]), ...anterior.map((p) => p[1])));
  const maxY = passo * 4;
  const x = (d: number) => P.l + ((d - 1) / 30) * (W - P.l - P.r);
  const y = (v: number) => H - P.b - (v / maxY) * (H - P.t - P.b);
  const degraus = (pts: (readonly [number, number])[]) => pts.map((p, k) => (k ? `H${x(p[0])}V${y(p[1])}` : `M${x(p[0])},${y(p[1])}`)).join("");
  const ultimo = atual[atual.length - 1] ?? [1, 0];
  const linha = useRef<SVGPathElement>(null);
  const mc = mesCurto(mes);

  useEffect(() => {
    const p = linha.current;
    if (!p) return;
    const L = p.getTotalLength();
    p.style.transition = "none";
    p.style.strokeDasharray = String(L);
    p.style.strokeDashoffset = String(L);
    p.getBoundingClientRect();
    p.style.transition = "stroke-dashoffset 1.4s cubic-bezier(.2,.8,.2,1)";
    p.style.strokeDashoffset = "0";
  }, []);

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Gasto acumulado em ${nomeMes(mes)} comparado ao mês anterior`}>
        <defs>
          <linearGradient id="ga" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#3d5afe" stopOpacity=".22" />
            <stop offset="1" stopColor="#3d5afe" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 1, 2, 3, 4].map((k) => {
          const v = k * passo;
          return (
            <g key={v}>
              <line x1={P.l} x2={W - P.r} y1={y(v)} y2={y(v)} stroke="#eef1f7" />
              <text x={P.l - 8} y={y(v) + 4} textAnchor="end" fontSize="11" fill="#8b93a8">
                {v === 0 ? "0" : `R$ ${v.toLocaleString("pt-BR")}`}
              </text>
            </g>
          );
        })}
        {[1, 7, 14, 21, 28].map((d) => (
          <text key={d} x={x(d)} y={H - 6} textAnchor="middle" fontSize="11" fill="#8b93a8">
            {d} {mc}
          </text>
        ))}
        <line x1={x(g.ate_dia)} x2={x(g.ate_dia)} y1={P.t} y2={y(0)} stroke="#d6dbe8" strokeDasharray="3 4" />
        {anterior.length > 0 && <path d={degraus(anterior)} fill="none" stroke="#b9c0d4" strokeWidth="2" strokeDasharray="5 5" />}
        {atual.length > 0 && (
          <>
            <path d={`${degraus(atual)}V${y(0)}H${x(1)}Z`} fill="url(#ga)" />
            <path ref={linha} d={degraus(atual)} fill="none" stroke="#3d5afe" strokeWidth="2.6" strokeLinejoin="round" />
          </>
        )}
        <circle cx={x(ultimo[0])} cy={y(ultimo[1])} r="9" fill="#3d5afe" opacity=".15" />
        <circle cx={x(ultimo[0])} cy={y(ultimo[1])} r="4.5" fill="#fff" stroke="#3d5afe" strokeWidth="2.5" />
      </svg>
      <div className="tip-dot" style={{ left: `${(x(ultimo[0]) / W) * 100}%`, top: `${(y(ultimo[1]) / H) * 100}%` }}>
        hoje, {brl(ultimo[1])}
      </div>
    </div>
  );
}

function Aneis({ g, total }: { g: Gastos; total: number }) {
  const C = 2 * Math.PI * 34;
  // frete, IPI e ST menos desconto: está no total do mês, mas em nenhum item
  const fora = r2(toNum(g.fora_dos_itens ?? "0"));
  const [cheio, setCheio] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setCheio(true), 60);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className="rings">
      {g.categorias.map((c) => {
        const v = toNum(c.total);
        const d = toNum(c.variacao_pct);
        const meta = CATEGORIAS[c.categoria];
        return (
          <div className="ring" key={c.categoria}>
            <div className="ring-g">
              <svg viewBox="0 0 76 76" aria-hidden="true">
                <circle className="bgc" cx="38" cy="38" r="34" />
                <circle className="fg" cx="38" cy="38" r="34" stroke={meta.cor} strokeDasharray={C} strokeDashoffset={cheio ? C * (1 - v / (total || 1)) : C} />
              </svg>
              <div className="ci" style={{ background: meta.cor }}>
                <Icon id={meta.icone} />
              </div>
            </div>
            <span>{meta.nome}</span>
            <b>{brl(v)}</b>
            {d !== 0 && (
              <small className={d > 0 ? "up" : "down"}>
                {d > 0 ? "▲" : "▼"} {Math.abs(d).toLocaleString("pt-BR", { minimumFractionDigits: 1 })}%
              </small>
            )}
          </div>
        );
      })}
      {fora !== 0 && (
        <div className="ring" key="fora">
          <div className="ring-g">
            <svg viewBox="0 0 76 76" aria-hidden="true">
              <circle className="bgc" cx="38" cy="38" r="34" />
              <circle className="fg" cx="38" cy="38" r="34" stroke="var(--faint)" strokeDasharray={C} strokeDashoffset={cheio ? C * (1 - Math.abs(fora) / (total || 1)) : C} />
            </svg>
            <div className="ci" style={{ background: "var(--faint)" }}>
              <Icon id="i-receipt" />
            </div>
          </div>
          <span>{fora > 0 ? "Frete e outros" : "Descontos"}</span>
          <b>{fora > 0 ? brl(fora) : `- ${brl(-fora)}`}</b>
          <small className="fora-s">fora dos itens</small>
        </div>
      )}
    </div>
  );
}

function Precos({ g }: { g: Gastos }) {
  return (
    <div className="pv">
      {g.precos.map((pr) => {
        const p = pr.historico.map((h) => toNum(h.preco));
        const ult = p.length - 1;
        const ch = (p[ult] / p[0] - 1) * 100;
        const mn = Math.min(...p);
        const rg = Math.max(...p) - mn || 1;
        const passo = 108 / Math.max(ult, 1);
        const pts = p.map((v, i) => `${i * passo + 2},${30 - ((v - mn) / rg) * 26}`).join(" ");
        const cls = ch > 0.05 ? "up" : ch < -0.05 ? "down" : "flat";
        const cor = cls === "up" ? "#d93a3f" : cls === "down" ? "#0f9f5a" : "#8b93a8";
        const rotulo = cls === "flat" ? "estável" : `${ch > 0 ? "▲" : "▼"} ${Math.abs(ch).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
        const m = (s: string) => mesCurto(Number(s.split("-")[1]));
        return (
          <div className="pv-r" key={pr.produto}>
            <CatIcon categoria={pr.categoria} />
            <div style={{ minWidth: 0 }}>
              <b>{nomeProduto(pr.produto)}</b>
              <small>
                {m(pr.historico[0].mes)} {brl(p[0])} → {m(pr.historico[ult].mes)} {brl(p[ult])}
              </small>
            </div>
            <svg className="sp" viewBox="0 0 110 34" aria-hidden="true">
              <polyline points={pts} fill="none" stroke={cor} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
              <circle cx={ult * passo + 2} cy={30 - ((p[ult] - mn) / rg) * 26} r="3" fill={cor} />
            </svg>
            <div className="pv-v">
              <b>{brl(p[ult])}</b>
              <br />
              <span className={`delta ${cls}`}>{rotulo}</span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
