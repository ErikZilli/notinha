"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { CatIcon, Icon } from "@/components/Icons";
import { useCountTo } from "@/components/useCountTo";
import { api, ApiError, type NotaResultado, type Regime } from "@/lib/api";
import { CATEGORIAS, brl, fmtNcm, fmtQtd, nomeProduto, pct, r2, toNum } from "@/lib/format";
import { AVISO_REGRA, CorrigirItem } from "@/components/CorrigirItem";
import { itensDaNota, juntarNomes, linhaNota, porCategoria, totalDaNota, type ItemVista, SELO_FONTE, seloOrigem } from "@/lib/nota";
import { gravarNotaAtual, useNotaAtual, useSessao } from "@/lib/sessao";

// cor pelo tratamento; o texto vem do motivo do backend (nunca deduzir cesta básica pela alíquota zero)
const CHIP: Record<string, [string, string]> = {
  zero: ["zero", "alíquota zero"],
  reduzida: ["est", "alíquota reduzida"],
  padrao: ["pad", "padrão"],
  seletivo: ["is", "padrão + Seletivo"],
};

/** Valor em destaque que não quebra linha: a fonte diminui conforme o tamanho do texto. */
function Valor({ texto, final, ...p }: { texto: string; final?: string } & React.HTMLAttributes<HTMLElement>) {
  // `final`: o texto quando a contagem animada terminar, para a fonte não pular no meio
  return (
    <b {...p} className={`valor-fluido${p.className ? ` ${p.className}` : ""}`} style={{ ["--len" as string]: (final ?? texto).length }}>
      {texto}
    </b>
  );
}

const REGIMES: { id: Regime; nome: string }[] = [
  { id: "lucro_real", nome: "Lucro real 9,25%" },
  { id: "lucro_presumido", nome: "Lucro presumido 3,65%" },
];

export default function Resultado() {
  const sessao = useSessao();
  const nota = useNotaAtual();

  if (nota === undefined) return null;
  if (nota === null) {
    return (
      <section className="screen" aria-label="Resultado da nota">
        <div className="card empty">
          <h2>Nenhuma nota lida ainda</h2>
          <p>Leia um cupom, um XML ou o link do QR code para ver o resultado aqui.</p>
          <Link className="btn btn-primary" href="/ler">
            <Icon id="i-scan" size={17} />
            Ler nota
          </Link>
        </div>
      </section>
    );
  }
  return <ResultadoNota resultado={nota} token={sessao?.token ?? ""} demo={sessao?.usuario.demo ?? false} />;
}

function ResultadoNota({ resultado, token, demo }: { resultado: NotaResultado; token: string; demo: boolean }) {
  const itens = useMemo(() => itensDaNota(resultado), [resultado]);
  const [editando, setEditando] = useState<ItemVista | null>(null);
  const [corrigido, setCorrigido] = useState<string | null>(null);
  const podeCorrigir = !demo && resultado.id !== null && resultado.status === "processada";
  const notaId = resultado.id;
  const total = totalDaNota(resultado, itens);
  const cats = porCategoria(itens);
  // frete, IPI, ST e desconto: estão no total, mas em nenhum item
  const comp = resultado.nota.composicao_total;
  const somaItens = cats.reduce((t, [, v]) => t + v, 0);
  const fora = r2(comp ? toNum(comp.diferenca) : total - somaItens);
  const totalAnimado = useCountTo(total, 700);
  const loja = resultado.nota.emitente.nome ?? "Loja";

  const porIa = itens.some((i) => i.fonte === "ia");
  return (
    <section className="screen" aria-label="Resultado da nota">
      <div className="ph">
        <div>
          <div className="kick">Resultado da nota</div>
          <h1>
            {itens.length} {itens.length === 1 ? "item" : "itens"}, {cats.length} {cats.length === 1 ? "categoria" : "categorias"}
          </h1>
          <p>
            Cada item ganhou categoria e classificação fiscal.{" "}
            {porIa
              ? "Os códigos marcados como estimativa são sugestões da IA."
              : itens.every((i) => i.fonte === "nota" || i.fonte === "tabela")
                ? "Os códigos vieram da própria nota."
                : "Os códigos vieram da nota ou de regras fixas, sem IA."}
          </p>
        </div>
        <Link className="btn btn-ghost" href="/ler">
          <Icon id="i-scan" size={17} />
          Ler outra nota
        </Link>
      </div>

      <div className="card r-head">
        <div className="store">
          <div className="store-ic">
            <Icon id="i-store" />
          </div>
          <div>
            <h2>
              {loja} {seloOrigem(resultado) && <span className="chip fic">{seloOrigem(resultado)}</span>}
            </h2>
            <p>{linhaNota(resultado)}</p>
          </div>
        </div>
        <div className="r-total">
          <span>Total pago</span>
          <Valor texto={brl(totalAnimado)} final={brl(total)} />
        </div>
      </div>

      <div className="r-grid">
        <div className="card">
          <div className="card-t">
            <h2>Itens</h2>
            {porIa ? (
              <span className="chip est">classificação por IA, estimativa</span>
            ) : itens.every((i) => i.fonte === "nota" || i.fonte === "tabela") ? (
              <span className="chip ok">NCM da própria nota</span>
            ) : null}
          </div>
          <table className="tbl">
            <thead>
              <tr>
                <th>Item</th>
                <th className="hide-sm">{porIa ? "NCM sugerido" : "NCM"}</th>
                <th className="hide-sm">Em 2027</th>
                <th className="n hide-sm">Imposto federal</th>
                <th className="n">Valor</th>
              </tr>
            </thead>
            <tbody>
              {itens.map((i) => (
                <LinhaItem key={i.numero} i={i} onCorrigir={podeCorrigir ? () => setEditando(i) : undefined} />
              ))}
            </tbody>
          </table>
          {corrigido ? (
            <p className="corr-ok" role="status">
              <Icon id="i-check" size={16} />
              <span>
                <b>{corrigido} corrigido.</b> {AVISO_REGRA}
              </span>
            </p>
          ) : (
            !podeCorrigir && (
              <p className="corr-dica">
                {demo
                  ? "Na conta de demonstração os itens não podem ser corrigidos. Crie sua conta para ajustar nome, categoria e NCM."
                  : "Esta nota não ficou salva na sua conta, por isso os itens não podem ser corrigidos."}
              </p>
            )
          )}
        </div>

        <div className="stackc">
          <CaixaImpostos resultado={resultado} itens={itens} token={token} />
          {editando && notaId !== null && (
            <CorrigirItem
              token={token}
              notaId={notaId}
              item={editando}
              aoFechar={() => setEditando(null)}
              aoSalvar={(r) => {
                setCorrigido(nomeProduto(r.nota.itens.find((x) => x.numero === editando.numero)?.nome ?? editando.nome));
                setEditando(null);
                gravarNotaAtual(r);
              }}
            />
          )}

          <div className="card">
            <div className="card-t">
              <h2>Por categoria</h2>
              <span className="s">nesta nota</span>
            </div>
            <div className="split">
              {cats.map(([c, v]) => (
                <i key={c} style={{ width: `${(v / total) * 100}%`, background: CATEGORIAS[c].cor }} />
              ))}
              {fora > 0 && <i className="split-fora" style={{ width: `${(fora / total) * 100}%` }} />}
            </div>
            <div className="split-l">
              {cats.map(([c, v]) => (
                <div key={c}>
                  <CatIcon categoria={c} />
                  <span style={{ margin: 0, color: "var(--text)", fontSize: "13.5px", fontWeight: 600 }}>
                    {CATEGORIAS[c].nome}
                    <span>{pct((v / total) * 100, 0)}</span>
                  </span>
                  <b>{brl(r2(v))}</b>
                </div>
              ))}
              {fora !== 0 && (
                <div className="fora">
                  <div className="cat-ic fora-ic">
                    <Icon id="i-receipt" />
                  </div>
                  <span style={{ margin: 0, color: "var(--text)", fontSize: "13.5px", fontWeight: 600 }}>
                    {fora > 0 ? "Frete e outros" : "Descontos"}
                    <span>{pct((Math.abs(fora) / total) * 100, 0)}</span>
                  </span>
                  <b>{fora > 0 ? brl(fora) : `- ${brl(-fora)}`}</b>
                </div>
              )}
            </div>
            {fora !== 0 && <p className="fora-exp">{comp?.explicacao ?? "O total da nota inclui valores que não estão nos itens."}</p>}
          </div>
        </div>
      </div>
    </section>
  );
}

function LinhaItem({ i, onCorrigir }: { i: ItemVista; onCorrigir?: () => void }) {
  const chip = i.tratamento ? CHIP[i.tratamento] : null;
  const rotulo = i.motivo2027?.rotulo ?? chip?.[1];
  return (
    <tr>
      <td>
        <div className="tn">
          <CatIcon categoria={i.categoria} />
          <div>
            <b>{i.nome}</b>
            <small>
              {fmtQtd(i.qtd)} {i.unidade === "KG" ? "kg" : "un."} · {CATEGORIAS[i.categoria].nome}
            </small>
            {onCorrigir && (
              <button type="button" className="corr-btn" onClick={onCorrigir} aria-label={`Corrigir ${i.nome}`}>
                <Icon id="i-edit" size={13} />
                Corrigir
              </button>
            )}
          </div>
        </div>
      </td>
      <td className="hide-sm">
        <div className="ncm">{fmtNcm(i.ncm)}</div>
        {i.confianca !== null ? (
          <div className="conf" title="estimativa da IA: confiança">
            <i style={{ ["--w" as string]: `${i.confianca}%` }} />
            {i.confianca}%
          </div>
        ) : (
          <div className={`conf${i.fonte === "usuario" ? " conf-user" : ""}`} title={i.motivo ?? undefined}>
            {i.fonte === "usuario" && i.motivo?.includes("outra nota") ? "sua regra" : SELO_FONTE[i.fonte]}
          </div>
        )}
      </td>
      <td className="hide-sm">{chip ? (
          <span className={`chip ${chip[0]}`} title={i.motivo2027?.detalhe}>
            {rotulo}
          </span>
        ) : (
          <span className="tax-na">sem cálculo</span>
        )}</td>
      <td className="n hide-sm tax-cell">
        {i.hoje !== null && i.ano2027 !== null ? (
          <>
            {brl(i.hoje)} → <b>{brl(i.ano2027)}</b>
          </>
        ) : (
          <span className="tax-na" title={i.avisos.join(" ")}>
            não calculado
          </span>
        )}
      </td>
      <td className="n">
        <b>{brl(i.total)}</b>
      </td>
    </tr>
  );
}

function CaixaImpostos({ resultado, itens, token }: { resultado: NotaResultado; itens: ItemVista[]; token: string }) {
  const imp = resultado.impostos;
  const semConta = imp?.itens_calculados === 0;
  const [mudando, setMudando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [barras, setBarras] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => setBarras(true), 60);
    return () => clearTimeout(t);
  }, []);

  if (!imp) {
    return (
      <div className="taxbox">
        <div className="card-t">
          <h2>Imposto federal desta compra</h2>
          <span className="chip est">estimativa</span>
        </div>
        <p className="txt-warn">Não deu para calcular os impostos desta nota agora. Os itens continuam salvos.</p>
      </div>
    );
  }

  const regime = imp.premissas.regime;
  const hoje = toNum(imp.total_hoje);
  const a27 = toNum(imp.total_2027);
  const dif = toNum(imp.diferenca);
  const max = Math.max(hoje, a27) || 1;
  // sem imposto hoje não há base para percentual
  const rel = hoje > 0 ? (a27 / hoje - 1) * 100 : null;
  const semImposto = !semConta && r2(hoje) === 0 && r2(a27) === 0;
  const aliq = toNum(imp.premissas.aliquota_pis_cofins);
  const cbs = toNum(imp.premissas.cbs_2027);
  const ibsUf = toNum(imp.premissas.ibs_uf_2027);
  const ibsMun = toNum(imp.premissas.ibs_mun_2027);
  const seletivo = itens.filter((i) => i.tratamento === "seletivo");
  const nomesSel = juntarNomes(seletivo);
  const semHoje = juntarNomes(itens.filter((i) => i.hoje === 0));
  // concorda com os nomes mostrados ("Forno já sai", "Arroz e feijão já saem"), não com a quantidade de linhas
  const qtdSemHoje = semHoje.includes(" e ") ? 2 : 1;
  // um item por motivo de benefício em 2027 (zero, reduzida, imune...), com o texto que o backend mandou
  const porMotivo = new Map<string, { detalhe: string; itens: ItemVista[] }>();
  for (const i of itens) {
    const m = i.motivo2027;
    if (!m || m.codigo === "padrao" || m.codigo === "seletivo") continue;
    porMotivo.set(m.codigo, { detalhe: m.detalhe, itens: [...(porMotivo.get(m.codigo)?.itens ?? []), i] });
  }
  const calculados = imp.itens.filter((i) => i.hoje != null);
  const hojeDaNota = calculados.length > 0 && calculados.every((i) => i.fonte_hoje === "nota");
  const motivoGeral = imp.motivo_sem_imposto ?? (porMotivo.size === 1 ? [...porMotivo.values()][0].detalhe : null);

  async function trocarRegime(r: Regime) {
    if (r === regime || !token) return;
    setErro(null);
    setMudando(true);
    try {
      gravarNotaAtual(
        resultado.id !== null
          ? await api.obterNota(token, resultado.id, r)
          : resultado.exemplo_publico
            ? await api.lerExemploPublico(token, resultado.exemplo_publico, r)
            : await api.lerExemplo(token, r),
      );
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : "Não consegui recalcular agora.");
    } finally {
      setMudando(false);
    }
  }

  return (
    <div className="taxbox" aria-busy={mudando}>
      <div className="card-t">
        <h2>Imposto federal desta compra</h2>
        <span className="chip est">estimativa</span>
      </div>
      <div className="tx-cols">
        <div className="tx">
          <span>Hoje</span>
          {semConta ? <b data-testid="imposto-hoje" className="tx-sem">sem cálculo</b> : <Valor data-testid="imposto-hoje" texto={brl(hoje)} />}
          <small>{hojeDaNota ? "PIS/Cofins da própria nota" : `PIS/Cofins (${pct(aliq, 2)})`}</small>
        </div>
        <div className="tx y27">
          <span>Em 2027, com a reforma</span>
          {semConta ? <b data-testid="imposto-2027" className="tx-sem">sem cálculo</b> : <Valor data-testid="imposto-2027" texto={brl(a27)} />}
          <small>CBS + IBS</small>
        </div>
      </div>
      <div className="tx-bars" aria-hidden="true">
        <div className="txb">
          Hoje
          <div>
            <i style={{ background: "#8f9bff", width: barras ? `${(hoje / max) * 100}%` : 0 }} />
          </div>
        </div>
        <div className="txb">
          2027
          <div>
            <i style={{ background: "var(--lime)", width: barras ? `${(a27 / max) * 100}%` : 0 }} />
          </div>
        </div>
      </div>
      <div className="diff">
        <Icon id="i-chart" size={16} style={{ color: dif > 0 ? "#ff9ea1" : "#7fe0ad" }} />
        <span>
          {semConta ? (
            <>Nenhum item desta nota entrou na conta, então não há comparação.</>
          ) : semImposto ? (
            <>
              <b>Sem imposto federal nos dois casos.</b>
              {motivoGeral && ` ${motivoGeral}`}
            </>
          ) : dif === 0 ? (
            <>Em 2027 esta compra pagaria <b>o mesmo</b> de imposto federal.</>
          ) : (
            <>
              Em 2027 esta compra pagaria{" "}
              <b>
                {brl(Math.abs(dif))} a {dif > 0 ? "mais" : "menos"}
              </b>
              {rel !== null && ` (${dif > 0 ? "+" : "-"}${pct(Math.abs(rel))})`}
              .
              {seletivo.length > 0 && (
                <>
                  {" "}
                  O Imposto Seletivo {seletivo.length > 1 ? "desses itens" : `do ${nomesSel.toLowerCase()}`} ainda não entra: o valor dele não foi definido em lei.
                </>
              )}
            </>
          )}
        </span>
      </div>
      {/* com o PIS/Cofins vindo da própria nota, o regime não muda a conta */}
      {!hojeDaNota && (
        <>
        <p className="seg-t">Como a loja paga imposto hoje (muda a conta de hoje):</p>
        <div className="seg" role="group" aria-label="Regime da loja">
          {REGIMES.map((r) => (
            <button key={r.id} type="button" aria-pressed={regime === r.id} disabled={mudando} onClick={() => trocarRegime(r.id)}>
              {r.nome}
            </button>
          ))}
        </div>
        </>
      )}
      {erro && (
        <p className="txt-warn" role="alert">
          {erro}
        </p>
      )}
      <ul className="prem">
        {imp.premissas.notas.length === 0 && (
          <li>
            <span>
              <b>Só imposto federal.</b> O ICMS (estadual) não muda em 2027, então fica de fora.
            </span>
          </li>
        )}
        <li>
          <span>
            <b>Hoje:</b> {hojeDaNota ? "PIS/Cofins como veio na própria nota." : `PIS/Cofins de ${pct(aliq, 2)} sobre o preço de cada item.`}
            {semHoje && ` ${semHoje} já não ${qtdSemHoje > 1 ? "pagam" : "paga"} PIS/Cofins.`}
          </span>
        </li>
        <li>
          <span>
            <b>2027:</b> CBS de {pct(cbs, 2)} + IBS de {pct(ibsUf + ibsMun, 2)} (2027 é o ano de teste do IBS).
          </span>
        </li>
        {[...porMotivo].map(([codigo, m]) => (
          <li key={codigo}>
            <span>
              <b>{juntarNomes(m.itens)}:</b> {m.detalhe}
            </span>
          </li>
        ))}
        {imp.itens_sem_calculo > 0 && imp.avisos.length === 0 && (
          <li>
            <span>
              <b>{imp.itens_sem_calculo} {imp.itens_sem_calculo === 1 ? "item ficou" : "itens ficaram"} fora da conta:</b> a calculadora oficial não aceitou a classificação.
            </span>
          </li>
        )}
        {[...imp.premissas.notas, ...imp.avisos].map((t) => (
          <li key={t}>
            <span>{t}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
