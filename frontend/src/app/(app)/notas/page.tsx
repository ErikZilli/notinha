"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icons";
import { api, ApiError, type Id, type NotaResumo } from "@/lib/api";
import { brl, mesCurto, partesData, toNum } from "@/lib/format";
import { gravarNotaAtual, useSessao } from "@/lib/sessao";

const msgErro = (e: unknown, padrao: string) => (e instanceof ApiError && e.status !== 0 ? e.message : e instanceof ApiError ? "Sem conexão com o servidor." : padrao);

export default function MinhasNotas() {
  const router = useRouter();
  const sessao = useSessao();
  const token = sessao?.token;
  const demo = sessao?.usuario.demo ?? false;
  const [busca, setBusca] = useState("");
  const [termo, setTermo] = useState("");
  const [notas, setNotas] = useState<{ chave: string; lista: NotaResumo[] } | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [tentativa, setTentativa] = useState(0);
  const [abrindo, setAbrindo] = useState<Id | null>(null);
  const [confirmar, setConfirmar] = useState<Id | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  // busca no servidor, 300 ms depois de parar de digitar
  useEffect(() => {
    const t = setTimeout(() => setTermo(busca.trim()), 300);
    return () => clearTimeout(t);
  }, [busca]);

  const chave = `${token}|${termo}|${tentativa}`;
  useEffect(() => {
    if (!token) return;
    let vivo = true;
    api
      .listarNotas(token, termo || undefined)
      .then((lista) => {
        if (!vivo) return;
        setNotas({ chave, lista });
        setErro(null);
      })
      .catch((e: unknown) => vivo && setErro(msgErro(e, "Não consegui carregar as notas.")));
    return () => {
      vivo = false;
    };
  }, [token, termo, chave]);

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

  async function excluir(id: Id) {
    if (!token) return;
    setAviso(null);
    try {
      await api.excluirNota(token, id);
      setConfirmar(null);
      setNotas((n) => n && { ...n, lista: n.lista.filter((x) => x.id !== id) });
      setAviso("Nota excluída.");
    } catch (e) {
      setConfirmar(null);
      setAviso(msgErro(e, "Não consegui excluir essa nota."));
    }
  }

  const lista = notas?.lista ?? null;
  const carregando = !erro && (notas === null || notas.chave !== chave);

  return (
    <section className="screen" aria-label="Minhas notas">
      <div className="ph">
        <div>
          <div className="kick">Minhas notas</div>
          <h1>Tudo o que você já leu</h1>
          <p>Busque pela loja ou por um produto, abra para ver o resultado de novo ou exclua o que não quer guardar.</p>
        </div>
        <button type="button" className="btn btn-ghost" onClick={() => router.push("/ler")}>
          <Icon id="i-scan" size={17} />
          Ler nova nota
        </button>
      </div>

      <div className="busca">
        <Icon id="i-search" size={18} />
        <label htmlFor="busca" className="sr-only">
          Buscar por loja ou produto
        </label>
        <input id="busca" type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Loja ou produto (ex.: arroz)" autoComplete="off" />
        {carregando && lista && <span className="spin" aria-label="Buscando" />}
      </div>

      {aviso && (
        <p className="nt-aviso" role="status">
          {aviso}
        </p>
      )}

      {erro ? (
        <div className="alert" role="alert">
          <Icon id="i-alert" size={17} />
          <span>{erro}</span>
          <button type="button" className="kp-ghost" onClick={() => setTentativa((t) => t + 1)}>
            Tentar de novo
          </button>
        </div>
      ) : lista === null ? (
        <div className="card nt-lista" aria-busy="true" aria-label="Carregando notas">
          {[0, 1, 2].map((i) => (
            <div key={i} className="nt-skel" />
          ))}
        </div>
      ) : lista.length === 0 ? (
        <div className="card empty">
          <Icon id={termo ? "i-search" : "i-receipt"} size={28} />
          <h2>{termo ? `Nada encontrado para "${termo}"` : "Você ainda não leu nenhuma nota"}</h2>
          <p>{termo ? "Tente o nome da loja ou só uma palavra do produto." : "Mande a foto do cupom, o XML ou a chave de 44 dígitos e ela aparece aqui."}</p>
          {!termo && (
            <button type="button" className="btn btn-primary" onClick={() => router.push("/ler")}>
              Ler a primeira nota
            </button>
          )}
        </div>
      ) : (
        <div className="card nt-lista">
          <div className="card-t">
            <h2>
              {lista.length} {lista.length === 1 ? "nota" : "notas"}
              {termo ? ` com "${termo}"` : ""}
            </h2>
            {demo && <span className="s">conta demo: só leitura</span>}
          </div>
          <ul className="notes">
            {lista.map((n) => {
              const d = partesData(n.data_emissao);
              const pedindo = confirmar === n.id;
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
                        {n.ficticia ? " · loja fictícia" : ""}
                      </small>
                    </div>
                    <div className="v">{abrindo === n.id ? <span className="spin" /> : brl(toNum(n.total))}</div>
                  </button>
                  {!demo &&
                    (pedindo ? (
                      <div className="nt-conf" role="group" aria-label={`Confirmar exclusão da nota de ${n.loja}`}>
                        <span>Excluir?</span>
                        <button type="button" className="btn btn-danger btn-sm" onClick={() => excluir(n.id)}>
                          Excluir
                        </button>
                        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setConfirmar(null)}>
                          Cancelar
                        </button>
                      </div>
                    ) : (
                      <button type="button" className="icon-btn" onClick={() => setConfirmar(n.id)} aria-label={`Excluir a nota de ${n.loja}`}>
                        <Icon id="i-trash" size={17} />
                      </button>
                    ))}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </section>
  );
}
