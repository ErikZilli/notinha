"use client";

import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Icon } from "@/components/Icons";
import { api, ApiError, type Categoria, type CorrecaoItem, type Id, type NcmOpcao, type NotaResultado } from "@/lib/api";
import { CATEGORIAS, fmtNcm } from "@/lib/format";
import type { ItemVista } from "@/lib/nota";

export const AVISO_REGRA = "Nas próximas notas este produto já vem assim.";

interface Props {
  token: string;
  notaId: Id;
  item: ItemVista;
  aoSalvar: (r: NotaResultado) => void;
  aoFechar: () => void;
}

/** Diálogo para corrigir nome, categoria e NCM de um item (PATCH /notas/{id}/itens/{n}). */
export function CorrigirItem({ token, notaId, item, aoSalvar, aoFechar }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [nome, setNome] = useState(item.nome);
  const [categoria, setCategoria] = useState<Categoria>(item.categoria);
  const [ncm, setNcm] = useState<NcmOpcao | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);

  // sem close() na limpeza: ele dispara onClose e desmontaria o diálogo no remonte do modo estrito
  useEffect(() => {
    const d = ref.current;
    if (d && !d.open) d.showModal();
  }, []);

  const mudou: CorrecaoItem = {
    ...(nome.trim() && nome.trim() !== item.nome ? { nome: nome.trim() } : {}),
    ...(categoria !== item.categoria ? { categoria } : {}),
    ...(ncm && ncm.ncm !== item.ncm ? { ncm: ncm.ncm } : {}),
  };
  const algo = Object.keys(mudou).length > 0;

  async function salvar(ev: FormEvent) {
    ev.preventDefault();
    if (!algo) return;
    setErro(null);
    setSalvando(true);
    try {
      aoSalvar(await api.corrigirItem(token, notaId, item.numero, mudou));
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : "Não consegui salvar a correção.");
      setSalvando(false);
    }
  }

  return (
    <dialog ref={ref} className="dlg" aria-labelledby="ci-t" onClose={aoFechar} onCancel={aoFechar}>
      <form onSubmit={salvar}>
        <div className="dlg-h">
          <div>
            <h2 id="ci-t">Corrigir item</h2>
            <p>
              No cupom: <code>{item.descricaoCupom}</code>
            </p>
          </div>
          <button type="button" className="icon-btn" onClick={aoFechar} aria-label="Fechar">
            <Icon id="i-x" size={18} />
          </button>
        </div>

        <div className="field">
          <label htmlFor="ci-nome">Nome</label>
          <input id="ci-nome" value={nome} maxLength={80} onChange={(e) => setNome(e.target.value)} autoComplete="off" />
        </div>

        <div className="field">
          <label htmlFor="ci-cat">Categoria</label>
          <select id="ci-cat" value={categoria} onChange={(e) => setCategoria(e.target.value as Categoria)}>
            {(Object.keys(CATEGORIAS) as Categoria[]).map((c) => (
              <option key={c} value={c}>
                {CATEGORIAS[c].nome}
              </option>
            ))}
          </select>
        </div>

        <BuscaNcm token={token} atual={item.ncm} escolhido={ncm} aoEscolher={setNcm} />

        <p className="dlg-regra" role="note">
          <Icon id="i-check" size={16} />
          {AVISO_REGRA}
        </p>

        {erro && (
          <div className="alert" role="alert">
            <Icon id="i-alert" size={17} />
            {erro}
          </div>
        )}

        <div className="dlg-acts">
          <button type="button" className="btn btn-ghost" onClick={aoFechar}>
            Cancelar
          </button>
          <button type="submit" className="btn btn-primary" disabled={!algo || salvando}>
            {salvando && <span className="spin spin-w" />}
            Salvar correção
          </button>
        </div>
      </form>
    </dialog>
  );
}

function BuscaNcm({ token, atual, escolhido, aoEscolher }: { token: string; atual: string | null; escolhido: NcmOpcao | null; aoEscolher: (n: NcmOpcao | null) => void }) {
  const id = useId();
  const [texto, setTexto] = useState("");
  const [res, setRes] = useState<{ termo: string; lista: NcmOpcao[]; erro?: string } | null>(null);
  const [ativo, setAtivo] = useState(-1);
  const termo = texto.trim();
  const valido = termo.length >= 2;

  useEffect(() => {
    if (!valido) return;
    let vivo = true;
    const t = setTimeout(() => {
      api
        .buscarNcm(token, termo)
        .then((lista) => vivo && (setRes({ termo, lista }), setAtivo(-1)))
        .catch((e: unknown) => vivo && setRes({ termo, lista: [], erro: e instanceof ApiError ? e.message : "Não consegui buscar na tabela agora." }));
    }, 250);
    return () => {
      vivo = false;
      clearTimeout(t);
    };
  }, [token, termo, valido]);

  const atualizado = valido && res?.termo === termo;
  const lista = atualizado ? res.lista : [];
  const aberto = valido && !escolhido;

  function escolher(n: NcmOpcao) {
    aoEscolher(n);
    setTexto("");
  }

  function tecla(e: KeyboardEvent<HTMLInputElement>) {
    if (!lista.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setAtivo((a) => (a + 1) % lista.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setAtivo((a) => (a <= 0 ? lista.length - 1 : a - 1));
    } else if (e.key === "Enter" && ativo >= 0) {
      e.preventDefault();
      escolher(lista[ativo]);
    }
  }

  return (
    <div className="field ncm-busca">
      <label htmlFor={`${id}-in`}>NCM (tabela oficial)</label>
      {escolhido ? (
        <div className="ncm-esc">
          <div>
            <b className="mono">{fmtNcm(escolhido.ncm)}</b>
            <span>{escolhido.descricao}</span>
            {escolhido.caminho && <small>{escolhido.caminho}</small>}
          </div>
          <button type="button" className="kp-ghost" onClick={() => aoEscolher(null)}>
            Trocar
          </button>
        </div>
      ) : (
        <>
          <input
            id={`${id}-in`}
            role="combobox"
            aria-expanded={aberto && lista.length > 0}
            aria-controls={`${id}-lb`}
            aria-autocomplete="list"
            aria-activedescendant={ativo >= 0 ? `${id}-op-${ativo}` : undefined}
            aria-describedby={`${id}-st`}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={tecla}
            placeholder={atual ? `Atual: ${fmtNcm(atual)}. Busque por código ou nome` : "Busque por código ou nome (ex.: arroz, 1006)"}
            autoComplete="off"
          />
          <small id={`${id}-st`} className="ncm-st" aria-live="polite">
            {!valido
              ? "Deixe em branco para manter o NCM atual."
              : !atualizado
                ? "Buscando..."
                : res.erro
                  ? res.erro
                  : lista.length
                    ? `${lista.length} ${lista.length === 1 ? "resultado" : "resultados"}`
                    : "Nada na tabela com esse termo."}
          </small>
          {aberto && lista.length > 0 && (
            <ul className="ncm-lb" role="listbox" id={`${id}-lb`} aria-label="NCMs encontrados">
              {lista.map((n, k) => (
                <li
                  key={n.ncm}
                  id={`${id}-op-${k}`}
                  role="option"
                  aria-selected={k === ativo}
                  onMouseDown={(e) => e.preventDefault()}
                  onClick={() => escolher(n)}
                >
                  <b className="mono">{fmtNcm(n.ncm)}</b>
                  <span>{n.descricao}</span>
                  {n.caminho && <small>{n.caminho}</small>}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
