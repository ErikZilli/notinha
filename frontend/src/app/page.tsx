"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSessao } from "@/lib/sessao";

/** Entrada: quem tem sessão vai para "Ler nota", quem não tem vai para o login. */
export default function Inicio() {
  const sessao = useSessao();
  const router = useRouter();
  useEffect(() => {
    if (sessao === undefined) return;
    router.replace(sessao ? "/ler" : "/entrar");
  }, [sessao, router]);
  return null;
}
