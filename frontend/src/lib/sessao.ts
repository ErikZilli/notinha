"use client";

import { useSyncExternalStore } from "react";
import type { NotaResultado, Sessao } from "@/lib/api/types";

/**
 * Estado do navegador: sessão (localStorage) e a última nota lida (sessionStorage).
 * O backend é outra origem e usa Bearer token; por isso o token fica no navegador.
 * `undefined` = ainda no servidor (não sabemos), `null` = sem valor.
 */
const EVENTO = "notinha:estado";

function criarLoja<T>(chave: string, area: () => Storage) {
  let rawCache: string | null | undefined;
  let valCache: T | null = null;

  const ler = (): T | null => {
    const raw = area().getItem(chave);
    if (raw !== rawCache) {
      rawCache = raw;
      try {
        valCache = raw ? (JSON.parse(raw) as T) : null;
      } catch {
        valCache = null;
      }
    }
    return valCache;
  };

  const assinar = (cb: () => void) => {
    window.addEventListener(EVENTO, cb);
    window.addEventListener("storage", cb);
    return () => {
      window.removeEventListener(EVENTO, cb);
      window.removeEventListener("storage", cb);
    };
  };

  const gravar = (v: T | null) => {
    if (v === null) area().removeItem(chave);
    else area().setItem(chave, JSON.stringify(v));
    window.dispatchEvent(new Event(EVENTO));
  };

  const useLoja = () => useSyncExternalStore<T | null | undefined>(assinar, ler, () => undefined);

  return { ler, gravar, useLoja };
}

const lojaSessao = criarLoja<Sessao>("notinha.sessao", () => localStorage);
const lojaNota = criarLoja<NotaResultado>("notinha.notaAtual", () => sessionStorage);

export const useSessao = lojaSessao.useLoja;
export const gravarSessao = (s: Sessao) => lojaSessao.gravar(s);
export function limparSessao() {
  lojaNota.gravar(null);
  lojaSessao.gravar(null);
}

export const useNotaAtual = lojaNota.useLoja;
export const gravarNotaAtual = (n: NotaResultado) => lojaNota.gravar(n);

/** Recado para a tela de entrada (sessão expirada, conta excluída). Some quando é lido. */
const lojaAviso = criarLoja<string>("notinha.aviso", () => sessionStorage);
export const useAvisoEntrada = lojaAviso.useLoja;
export const gravarAvisoEntrada = (t: string) => lojaAviso.gravar(t);
export const limparAvisoEntrada = () => lojaAviso.gravar(null);
