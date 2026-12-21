"use client";

import { useSyncExternalStore } from "react";

/** evento do Chrome/Edge/Android que permite abrir o pedido de instalação pelo botão */
interface PedidoInstalacao extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

let pedido: PedidoInstalacao | null = null;
let iniciado = false;
const ouvintes = new Set<() => void>();
const avisar = () => ouvintes.forEach((f) => f());

function iniciar() {
  if (iniciado || typeof window === "undefined") return;
  iniciado = true;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    pedido = e as PedidoInstalacao;
    avisar();
  });
  window.addEventListener("appinstalled", () => {
    pedido = null;
    avisar();
  });
  // em dev o service worker atrapalha o recarregamento do Next: só em produção
  if (process.env.NODE_ENV === "production" && "serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }
}

function assinar(f: () => void) {
  iniciar();
  ouvintes.add(f);
  return () => ouvintes.delete(f);
}

/** `instalar` só existe quando o navegador oferece a instalação (e o app ainda não está instalado). */
export function useInstalar(): (() => Promise<boolean>) | null {
  const p = useSyncExternalStore(assinar, () => pedido, () => null);
  if (!p) return null;
  return async () => {
    await p.prompt();
    const { outcome } = await p.userChoice;
    pedido = null;
    avisar();
    return outcome === "accepted";
  };
}

/** registra o service worker mesmo em telas sem o botão de instalar */
export function usePwa() {
  useSyncExternalStore(assinar, () => pedido, () => null);
}
