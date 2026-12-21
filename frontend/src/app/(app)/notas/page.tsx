"use client";

import { seloOrigem } from "@/lib/nota";
import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { Icon } from "@/components/Icons";
import { api, ApiError, type FiltroNotas, type Id, type NotaResumo } from "@/lib/api";
import { baixar } from "@/lib/csv";
import { brl, mesCurto, partesData, toNum } from "@/lib/format";
import { hojeSp, periodo, PERIODOS, type Periodo } from "@/lib/periodo";
import { gravarNotaAtual, useSessao } from "@/lib/sessao";

/** notas por página */
const LIMITE = 10;
/** segundos para desfazer uma exclusão */
const SEGUNDOS_DESFAZER = 6;

const msgErro = (e: unknown, padrao: string) =>
  e instanceof ApiError ? (e.status === 0 ? "Sem conexão com o servidor." : e.message) : padrao;

interface Pendente {
  nota: NotaResumo;
  timer: ReturnType<typeof setTimeout>;
}

export default function MinhasNotas() {
  const router = useRouter();
  const sessao = useSessao();
  const token = sessao?.token;
  const demo = sessao?.usuario.demo ?? false;

  const [busca, setBusca] = useState("");
  const [termo, setTermo] = useState("");
  const [per, setPer] = useState<Periodo>("tudo");
  // datas do período escolhido: calculadas no clique (hoje não pode ser lido durante o render)
  const [preset, setPreset] = useState<{ de?: string; ate?: string }>({});
  const [deLivre, setDeLivre] = useState("");
  const [ateLivre, setAteLivre] = useState("");
  const [tentativa, setTentativa] = useState(0);
  const [pagina, setPagina] = useState<{ chave: string; notas: NotaResumo[]; total: number } | null>(null);
  const [erro, setErro] = useState<{ chave: string; msg: string } | null>(null);
  const [maisCarregando, setMaisCarregando] = useState(false);
  const [abrindo, setAbrindo] = useState<Id | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [exportando, setExportando] = useState(false);
  const [pendente, setPendente] = useState<NotaResumo | null>(null);
  const pendenteRef = useRef<Pendente | null>(null);
  // a limpeza do efeito roda com o token do primeiro render: guardar o atual
  const tokenRef = useRef(token);
  useEffect(() => {
    tokenRef.current = token;
  }, [token]);

  const intervalo = per === "livre" ? { de: deLivre || undefined, ate: ateLivre || undefined } : preset;
  const datasRuins = per === "livre" && !!deLivre && !!ateLivre && deLivre > ateLivre;
  const filtro: FiltroNotas = { busca: termo || undefined, ...intervalo };
  const chave = JSON.stringify([token, filtro, tentativa]);

  // busca no servidor 300 ms depois de parar de digitar
  useEffect(() => {
    const t = setTimeout(() => setTermo(busca.trim()), 300);
    return () => clearTimeout(t);
  }, [busca]);

  useEffect(() => {
    if (!token || datasRuins) return;
    let vivo = true;
    const f: FiltroNotas = JSON.parse(chave)[1];
    api
      .listarNotas(token, { ...f, limite: LIMITE, offset: 0 })
      .then((p) => vivo && setPagina({ chave, ...p }))
      .catch((e: unknown) => vivo && setErro({ chave, msg: msgErro(e, "Não consegui carregar as notas.") }));
    return () => {
      vivo = false;
    };
  }, [token, chave, datasRuins]);


  const atual = pagina?.chave === chave ? pagina : null;
  const erroAtual = erro?.chave === chave ? erro.msg : null;
  const visiveis = (atual?.notas ?? pagina?.notas ?? null)?.filter((n) => n.id !== pendente?.id) ?? null;
  const total = (atual?.total ?? pagina?.total ?? 0) - (pendente && visiveis ? 1 : 0);
  const carregando = !erroAtual && !datasRuins && atual === null;

  function escolherPeriodo(p: Periodo) {
    setPer(p);
    setPreset(p === "livre" ? {} : periodo(p, hojeSp()));
  }

  async function carregarMais() {
    if (!token || !atual) return;
    setMaisCarregando(true);
    try {
      const p = await api.listarNotas(token, { ...filtro, limite: LIMITE, offset: atual.notas.length });
      setPagina({ chave, notas: [...atual.notas, ...p.notas.filter((n) => !atual.notas.some((x) => x.id === n.id))], total: p.total });
    } catch (e) {
      setAviso(msgErro(e, "Não consegui carregar mais notas."));
    } finally {
      setMaisCarregando(false);
    }
  }

  async function abrir(id: Id) {
    if (!token) return;
    setAbrindo(id);
    setAviso(null);
    try {
      gravarNotaAtual(await api.obterNota(token, id));
      router.push("/resultado");
    } catch (e) {
      setAviso(msgErro(e, "Não consegui abrir essa nota."));
    } finally {
      setAbrindo(null);
    }
  }

  function confirmarPendente() {
    const p = pendenteRef.current;
    const tk = tokenRef.current;
    if (!p || !tk) return;
    clearTimeout(p.timer);
    pendenteRef.current = null;
    setPendente(null);
    api
      .excluirNota(tk, p.nota.id)
      .then(() => setPagina((pg) => pg && { ...pg, notas: pg.notas.filter((n) => n.id !== p.nota.id), total: pg.total - 1 }))
      .catch((e: unknown) => setAviso(`${msgErro(e, "Não consegui excluir a nota.")} A nota de ${p.nota.loja} voltou para a lista.`));
  }

  // exclusão pendente: sai de vez ao sair da tela (o Activity do Next roda a limpeza ao esconder)
  // e ao recarregar ou fechar a aba (pagehide; o DELETE usa keepalive e termina depois da página)
  const aoSair = useEffectEvent(() => confirmarPendente());
  useEffect(() => {
    const f = () => aoSair();
    window.addEventListener("pagehide", f);
    return () => {
      window.removeEventListener("pagehide", f);
      aoSair();
    };
  }, []);

  function excluir(n: NotaResumo) {
    confirmarPendente();
    setAviso(null);
    const timer = setTimeout(confirmarPendente, SEGUNDOS_DESFAZER * 1000);
    pendenteRef.current = { nota: n, timer };
    setPendente(n);
  }

  function desfazer() {
    const p = pendenteRef.current;
    if (!p) return;
    clearTimeout(p.timer);
    pendenteRef.current = null;
    setPendente(null);
    setAviso(`Nota de ${p.nota.loja} mantida.`);
  }

  async function exportar() {
    if (!token) return;
    setExportando(true);
    setAviso(null);
    try {
      const blob = await api.exportarNotasCsv(token, filtro);
      const sufixo = intervalo.de || intervalo.ate ? `-${intervalo.de ?? "inicio"}-a-${intervalo.ate ?? "hoje"}` : "";
      baixar(blob, `notinha-notas${sufixo}.csv`);
      setAviso("CSV baixado: uma linha por item, pronto para o Excel.");
    } catch (e) {
      setAviso(msgErro(e, "Não consegui gerar o CSV."));
    } finally {
      setExportando(false);
    }
  }

  const filtrando = !!termo || per !== "tudo";

  return (
    <section className="screen" aria-label="Minhas notas">
      <div className="ph">
        <div>
          <div className="kick">Minhas notas</div>
          <h1>Tudo o que você já leu</h1>
          <p>Busque pela loja ou por um produto, filtre por período, abra para ver o resultado de novo ou exclua o que não quer guardar.</p>
        </div>
        <div className="ph-acts">
          <button type="button" className="btn btn-ghost" onClick={exportar} disabled={exportando || !total}>
            {exportando ? <span className="spin" /> : <Icon id="i-download" size={17} />}
            Exportar CSV
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => router.push("/ler")}>
            <Icon id="i-scan" size={17} />
            Ler nova nota
          </button>
        </div>
      </div>

      <div className="filtros">
        <div className="busca">
          <Icon id="i-search" size={18} />
          <label htmlFor="busca" className="sr-only">
            Buscar por loja ou produto
          </label>
          <input id="busca" type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Loja ou produto (ex.: arroz)" autoComplete="off" />
          {carregando && visiveis && <span className="spin" aria-label="Buscando" />}
        </div>
        <div className="seg seg-claro per" role="group" aria-label="Período">
          {PERIODOS.map((p) => (
            <button key={p.id} type="button" aria-pressed={per === p.id} onClick={() => escolherPeriodo(p.id)}>
              {p.nome}
            </button>
          ))}
        </div>
        {per === "livre" && (
          <div className="datas">
            <label>
              De
              <input type="date" value={deLivre} max={ateLivre || undefined} onChange={(e) => setDeLivre(e.target.value)} />
            </label>
            <label>
              Até
              <input type="date" value={ateLivre} min={deLivre || undefined} onChange={(e) => setAteLivre(e.target.value)} />
            </label>
            {datasRuins && <small className="campo-erro">A data inicial é depois da final.</small>}
          </div>
        )}
      </div>

      {aviso && (
        <p className="nt-aviso" role="status">
          {aviso}
        </p>
      )}

      {erroAtual ? (
        <div className="alert" role="alert">
          <Icon id="i-alert" size={17} />
          <span>{erroAtual}</span>
          <button type="button" className="kp-ghost" onClick={() => setTentativa((t) => t + 1)}>
            Tentar de novo
          </button>
        </div>
      ) : visiveis === null ? (
        <div className="card nt-lista" aria-busy="true" aria-label="Carregando notas">
          {[0, 1, 2].map((i) => (
            <div key={i} className="nt-skel" />
          ))}
        </div>
      ) : visiveis.length === 0 ? (
        <div className="card empty">
          <Icon id={filtrando ? "i-search" : "i-receipt"} size={28} />
          <h2>{termo ? `Nada encontrado para "${termo}"` : filtrando ? "Nenhuma nota nesse período" : "Você ainda não leu nenhuma nota"}</h2>
          <p>
            {termo
              ? "Tente o nome da loja ou só uma palavra do produto."
              : filtrando
                ? "Escolha outro período ou veja todas."
                : "Mande a foto do cupom, o XML ou a chave de 44 dígitos e ela aparece aqui."}
          </p>
          {filtrando ? (
            <button
              type="button"
              className="btn btn-ghost"
              onClick={() => {
                setBusca("");
                setTermo("");
                escolherPeriodo("tudo");
              }}
            >
              Ver todas as notas
            </button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => router.push("/ler")}>
              Ler a primeira nota
            </button>
          )}
        </div>
      ) : (
        <div className="card nt-lista" aria-busy={carregando}>
          <div className="card-t">
            <h2>
              {total} {total === 1 ? "nota" : "notas"}
              {termo ? ` com "${termo}"` : ""}
            </h2>
            {demo && <span className="s">conta demo: só leitura</span>}
          </div>
          <ul className="notes">
            {visiveis.map((n) => {
              const d = partesData(n.data_emissao);
              return (
                <li className="note nt-item" key={String(n.id)}>
                  <button type="button" className="nt-abrir" onClick={() => abrir(n.id)} disabled={abrindo !== null} aria-label={`Abrir a nota de ${n.loja}`}>
                    <div className="d">
                      <b>{d?.dia ?? ""}</b>
                      <span>{d ? mesCurto(d.mes) : ""}</span>
                    </div>
                    <div>
                      <strong>{n.loja}</strong>
                      <small>
                        {n.qtd_itens} {n.qtd_itens === 1 ? "item" : "itens"}
                        {d ? ` · ${d.ano}` : ""}
                        {seloOrigem(n) ? ` · ${seloOrigem(n)}` : ""}
                      </small>
                    </div>
                    <div className="v">{abrindo === n.id ? <span className="spin" /> : brl(toNum(n.total))}</div>
                  </button>
                  {!demo && (
                    <button type="button" className="icon-btn" onClick={() => excluir(n)} aria-label={`Excluir a nota de ${n.loja}`}>
                      <Icon id="i-trash" size={17} />
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
          {visiveis.length < total && (
            <div className="nt-mais">
              <span>
                Mostrando {visiveis.length} de {total}
              </span>
              <button type="button" className="btn btn-ghost" onClick={carregarMais} disabled={maisCarregando}>
                {maisCarregando && <span className="spin" />}
                Carregar mais
              </button>
            </div>
          )}
        </div>
      )}

      {pendente && (
        <div className="toast" role="status" key={String(pendente.id)}>
          <span>
            Nota de <b>{pendente.loja}</b> excluída.
          </span>
          <button type="button" onClick={desfazer}>
            <Icon id="i-undo" size={16} />
            Desfazer
          </button>
          <i className="toast-t" style={{ animationDuration: `${SEGUNDOS_DESFAZER}s` }} aria-hidden="true" />
        </div>
      )}
    </section>
  );
}
