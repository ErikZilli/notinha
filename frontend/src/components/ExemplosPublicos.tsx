"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icons";
import { api, ApiError, type ExemploPublico } from "@/lib/api";
import { brl, toNum } from "@/lib/format";
import { gravarNotaAtual } from "@/lib/sessao";

const COR: Record<ExemploPublico["tipo"], string> = { "NF-e": "t-nfe", "NFC-e": "t-nfce", "NFS-e": "t-nfse" };

/** Galeria de notas reais de fonte pública: um clique processa e abre o Resultado. */
export function ExemplosPublicos({ token }: { token: string }) {
  const router = useRouter();
  const [lista, setLista] = useState<ExemploPublico[] | null>(null);
  const [erroLista, setErroLista] = useState<string | null>(null);
  const [abrindo, setAbrindo] = useState<string | null>(null);
  const [erro, setErro] = useState<{ id: string; msg: string } | null>(null);
  const [tentativa, setTentativa] = useState(0);

  useEffect(() => {
    let vivo = true;
    api
      .listarExemplos(token)
      .then((l) => {
        if (!vivo) return;
        setLista(l);
        setErroLista(null);
      })
      .catch((e: unknown) => vivo && setErroLista(e instanceof ApiError && e.status !== 0 ? e.message : "Sem conexão com o servidor."));
    return () => {
      vivo = false;
    };
  }, [token, tentativa]);

  async function abrir(ex: ExemploPublico) {
    setErro(null);
    setAbrindo(ex.id);
    try {
      gravarNotaAtual(await api.lerExemploPublico(token, ex.id));
      router.push("/resultado");
    } catch (e) {
      setErro({ id: ex.id, msg: e instanceof ApiError ? e.message : "Não consegui abrir esse exemplo." });
    } finally {
      setAbrindo(null);
    }
  }

  // sem exemplos no servidor: a seção não aparece
  if (lista && lista.length === 0) return null;

  return (
    <section className="exemplos" aria-labelledby="t-exemplos">
      <div className="ex-head">
        <div>
          <div className="kick">Exemplos públicos</div>
          <h2 id="t-exemplos">Sem nota em mãos? Teste com uma de verdade.</h2>
          <p>Notas reais publicadas em repositórios abertos e manuais oficiais, sem dados pessoais. Um clique e você vê o resultado.</p>
        </div>
      </div>

      {erroLista ? (
        <div className="alert" role="alert">
          <Icon id="i-alert" size={17} />
          <span>Não consegui carregar os exemplos. {erroLista}</span>
          <button type="button" className="kp-ghost" onClick={() => setTentativa((t) => t + 1)}>
            Tentar de novo
          </button>
        </div>
      ) : !lista ? (
        <div className="ex-grid" aria-busy="true" aria-label="Carregando exemplos">
          {[0, 1, 2].map((i) => (
            <div key={i} className="ex-card ex-skel" />
          ))}
        </div>
      ) : (
        <ul className="ex-grid">
          {lista.map((ex) => (
            <li key={ex.id} className="ex-card">
              <div className="ex-top">
                <span className={`ex-tipo ${COR[ex.tipo] ?? ""}`}>{ex.tipo}</span>
                <span className="ex-uf">
                  {ex.formato === "foto" ? "foto do cupom" : "XML"}
                  {ex.uf ? ` · ${ex.uf}` : ""}
                </span>
              </div>
              <h3>{ex.titulo}</h3>
              <p className="ex-emit">{ex.emitente}</p>
              <p className="ex-dest">{ex.destaque}</p>
              <dl className="ex-num">
                {ex.qtd_itens != null && (
                  <div>
                    <dt>Itens</dt>
                    <dd>{ex.qtd_itens}</dd>
                  </div>
                )}
                {ex.total != null && (
                  <div>
                    <dt>Total</dt>
                    <dd>{brl(toNum(ex.total))}</dd>
                  </div>
                )}
              </dl>
              <p className="ex-fonte">
                Fonte:{" "}
                {ex.fonte_url ? (
                  <a href={ex.fonte_url} target="_blank" rel="noopener noreferrer">
                    {ex.fonte}
                    <span className="sr-only"> (abre em outra aba)</span>
                  </a>
                ) : (
                  ex.fonte
                )}
              </p>
              {erro?.id === ex.id && (
                <p className="ex-erro" role="alert">
                  {erro.msg}
                </p>
              )}
              <button type="button" className="btn btn-primary" onClick={() => abrir(ex)} disabled={abrindo !== null} aria-label={`Ler o exemplo: ${ex.titulo}`}>
                {abrindo === ex.id ? <span className="spin spin-w" /> : <Icon id="i-scan" size={16} />}
                {abrindo === ex.id ? "Lendo..." : "Ler esta nota"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
