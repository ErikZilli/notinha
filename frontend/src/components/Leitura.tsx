"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { CatIcon, Icon } from "@/components/Icons";
import { useCountTo } from "@/components/useCountTo";
import type { NotaResultado } from "@/lib/api/types";
import { brl, fmtData, fmtQtd, num, partesData } from "@/lib/format";
import { itensDaNota, nomeCategoria, tipoNota, totalDaNota, type ItemVista } from "@/lib/nota";

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms));

function Tag({ i }: { i: ItemVista }) {
  if (i.tratamento === "zero") return <span className="tg zero">cesta básica</span>;
  if (i.tratamento === "seletivo") return <span className="tg is">Imposto Seletivo</span>;
  return null;
}

/** QR decorativo e determinístico (o mesmo do mockup). */
function QrFicticio() {
  const rects = useMemo(() => {
    const n = 25;
    let s = 7;
    const rnd = () => {
      s = (s * 9301 + 49297) % 233280;
      return s / 233280;
    };
    const inF = (x: number, y: number) => (x < 8 && y < 8) || (x > 16 && y < 8) || (x < 8 && y > 16);
    const out: [number, number][] = [];
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (!inF(x, y) && rnd() > 0.52) out.push([x, y]);
    return out;
  }, []);
  const finder = (x: number, y: number) => (
    <g key={`${x}-${y}`}>
      <rect x={x} y={y} width="7" height="7" />
      <rect x={x + 1} y={y + 1} width="5" height="5" fill="#fbf9f2" />
      <rect x={x + 2} y={y + 2} width="3" height="3" />
    </g>
  );
  return (
    <svg viewBox="0 0 25 25" shapeRendering="crispEdges" aria-hidden="true">
      <g fill="#23262d">
        {rects.map(([x, y]) => (
          <rect key={`${x}.${y}`} x={x} y={y} width="1" height="1" />
        ))}
        {finder(0, 0)}
        {finder(18, 0)}
        {finder(0, 18)}
      </g>
    </svg>
  );
}

const fmtCnpj = (c: string) => {
  const d = c.replace(/\D/g, "");
  return d.length === 14 ? `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}` : c;
};

const grupos4 = (s: string) => s.replace(/\D/g, "").replace(/(.{4})/g, "$1 ").trim();

/** Palco escuro: cupom com o feixe de leitura à esquerda e os itens "saltando" à direita. */
export function Leitura({ resultado, onVerResultado }: { resultado: NotaResultado; onVerResultado: () => void }) {
  const itens = useMemo(() => itensDaNota(resultado), [resultado]);
  const total = totalDaNota(resultado, itens);
  const n = itens.length;
  const { nota } = resultado;
  const p = partesData(nota.data_emissao);

  const [rodada, setRodada] = useState(0);
  const [lidos, setLidos] = useState(0);
  const [quente, setQuente] = useState(-1);
  const [flash, setFlash] = useState(-1);
  const [feixe, setFeixe] = useState({ top: 0, on: false });
  const [pronto, setPronto] = useState(false);

  const papel = useRef<HTMLDivElement>(null);
  const linhas = useRef<(HTMLDivElement | null)[]>([]);

  useEffect(() => {
    let vivo = true;
    // notas longas leem mais rápido para a animação não passar de uns 6 s
    const passo = Math.max(140, Math.min(380, 4800 / Math.max(n, 1) - 240));
    (async () => {
      setLidos(0);
      setQuente(-1);
      setPronto(false);
      setFeixe({ top: 0, on: false });
      await espera(900);
      for (let k = 0; k < n; k++) {
        if (!vivo) return;
        const row = linhas.current[k];
        const top = row && papel.current ? papel.current.offsetTop + row.offsetTop + row.offsetHeight / 2 - 11 : 0;
        setFeixe({ top, on: true });
        setQuente(k);
        await espera(passo);
        if (!vivo) return;
        setLidos(k + 1);
        setFlash(k);
        await espera(240);
        if (!vivo) return;
      }
      setQuente(-1);
      setFlash(-1);
      setFeixe((f) => ({ ...f, on: false }));
      setPronto(true);
    })();
    return () => {
      vivo = false;
    };
  }, [rodada, n]);

  const somaAlvo = itens.slice(0, lidos).reduce((s, i) => s + i.total, 0);
  const soma = useCountTo(somaAlvo);
  const confere = Math.abs(itens.reduce((s, i) => s + i.total, 0) - total) < 0.01;
  const loja = nota.emitente.nome ?? "Loja";

  return (
    <div className="stage">
      <div className="stage-l">
        <div className="stage-tag">
          <span className="live" />
          {pronto ? "Leitura concluída" : "Lendo a foto"}
        </div>
        <div className="paper-wrap" key={`papel-${rodada}`}>
          <span className="corner tl" />
          <span className="corner tr" />
          <span className="corner bl" />
          <span className="corner br" />
          <div className="beam" style={{ top: feixe.top, opacity: feixe.on ? 1 : 0 }} />
          <div className="paper" ref={papel} aria-label={`Cupom de ${loja}`} role="img">
            <div className="p-c p-store">{loja.toUpperCase()}</div>
            {resultado.ficticia && <div className="p-c">LOJA FICTÍCIA PARA DEMONSTRAÇÃO</div>}
            {nota.emitente.endereco && <div className="p-c">{nota.emitente.endereco.toUpperCase()}</div>}
            {nota.emitente.cnpj && <div className="p-c">CNPJ {fmtCnpj(nota.emitente.cnpj)}</div>}
            <div className="p-sep" />
            <div className="p-c" style={{ fontSize: "9.4px" }}>
              DOCUMENTO AUXILIAR DA NOTA FISCAL
              <br />
              {nota.modelo === "55" ? "ELETRÔNICA" : "DE CONSUMIDOR ELETRÔNICA"}
            </div>
            <div className="p-sep" />
            <div className="p-head">
              <span>#</span>
              <span>DESCRIÇÃO</span>
              <span>VL TOTAL</span>
            </div>
            <div>
              {itens.map((i, k) => (
                <div
                  key={i.numero}
                  ref={(el) => {
                    linhas.current[k] = el;
                  }}
                  className={`p-row${k === quente ? " hot" : k < lidos && k !== quente ? " read" : ""}`}
                >
                  <span>{i.codigo}</span>
                  <span className="d">
                    {i.descricaoCupom}
                    <small>
                      {fmtQtd(i.qtd)} {i.unidade} x {num(i.unitario)}
                    </small>
                  </span>
                  <span>{num(i.total)}</span>
                </div>
              ))}
            </div>
            <div className="p-sep" />
            <div className="p-line">
              <span>QTD. TOTAL DE ITENS</span>
              <span>{n}</span>
            </div>
            <div className="p-tot">
              <span>VALOR A PAGAR R$</span>
              <span>{num(total)}</span>
            </div>
            {nota.forma_pagamento && (
              <div className="p-line">
                <span>{nota.forma_pagamento.toUpperCase()}</span>
                <span>{num(total)}</span>
              </div>
            )}
            <div className="p-sep" />
            <div className="p-c">CONSUMIDOR NÃO IDENTIFICADO</div>
            {nota.numero && (
              <div className="p-c">
                {tipoNota(resultado)} Nº {nota.numero}
                {nota.serie ? ` SÉRIE ${nota.serie}` : ""}
              </div>
            )}
            {p && (
              <div className="p-c">
                {fmtData(nota.data_emissao)} {p.hora ? `${p.hora}:${p.min}${p.seg ? `:${p.seg}` : ""}` : ""}
              </div>
            )}
            {nota.chave && (
              <div className="p-qr">
                <QrFicticio />
                <div>
                  CHAVE DE ACESSO
                  <br />
                  {grupos4(nota.chave)}
                  {resultado.ficticia && (
                    <>
                      <br />
                      (FICTÍCIA)
                    </>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="stage-r">
        <div className="sr-head">
          <div>
            <h2 aria-live="polite">
              {pronto ? (
                <>
                  Pronto. <em>{n} itens</em> organizados.
                </>
              ) : (
                <>
                  Encontrando os <em>itens</em>...
                </>
              )}
            </h2>
            <p>
              {loja}
              {nota.data_emissao ? ` · ${fmtData(nota.data_emissao)}` : ""} · {tipoNota(resultado)}
            </p>
          </div>
          <button type="button" className="replay" onClick={() => setRodada((r) => r + 1)}>
            <Icon id="i-replay" />
            Rever
          </button>
        </div>
        <div className="prog">
          <span>
            {lidos} de {n}
          </span>
          <div className="prog-bar" role="progressbar" aria-label="Itens lidos" aria-valuemin={0} aria-valuemax={n} aria-valuenow={lidos}>
            <i style={{ width: `${n ? (lidos / n) * 100 : 0}%` }} />
          </div>
        </div>
        <ul className="items" aria-label="Itens encontrados">
          {itens.map((i, k) => (
            <li key={i.numero} className={`it${k < lidos ? " in" : ""}${k === flash ? " flash" : ""}`} aria-hidden={k >= lidos}>
              <CatIcon categoria={i.categoria} />
              <div style={{ minWidth: 0 }}>
                <div className="it-n">{i.nome}</div>
                <div className="it-m">
                  {fmtQtd(i.qtd)} {i.unidade === "KG" ? "kg" : "un."} · {nomeCategoria(i.categoria)}
                  <Tag i={i} />
                </div>
              </div>
              <div className="it-v">
                {brl(i.total)}
                <small>{i.qtd > 1 && i.unidade !== "KG" ? `${fmtQtd(i.qtd)} x ${num(i.unitario)}` : "\u00a0"}</small>
              </div>
            </li>
          ))}
        </ul>
        <div className="sr-foot">
          <div>
            <div className="sum">
              <b>{brl(soma)}</b>
              <span>de {brl(total)}</span>
            </div>
            <div className={`match${pronto ? " on" : ""}`}>
              <Icon id={confere ? "i-check" : "i-alert"} size={15} />
              {confere ? "Soma dos itens confere com o total do cupom" : "Soma dos itens não bate com o total (pode ter desconto)"}
            </div>
          </div>
          <button type="button" className="btn btn-lime" disabled={!pronto} onClick={onVerResultado}>
            Ver resultado
            <Icon id="i-arrow" size={17} />
          </button>
        </div>
      </div>
    </div>
  );
}
