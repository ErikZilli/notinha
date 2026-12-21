"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Icon, Logo } from "@/components/Icons";
import { SESSAO_EXPIRADA, api } from "@/lib/api";
import { useInstalar } from "@/lib/pwa";
import { gravarAvisoEntrada, limparSessao, useSessao } from "@/lib/sessao";

const TELAS = [
  { href: "/ler", icone: "i-scan", nome: "Ler nota", curto: "Ler nota" },
  { href: "/resultado", icone: "i-receipt", nome: "Resultado da nota", curto: "Resultado" },
  { href: "/gastos", icone: "i-chart", nome: "Meus gastos", curto: "Gastos" },
  { href: "/notas", icone: "i-list", nome: "Minhas notas", curto: "Notas" },
];

function iniciais(nome: string) {
  const p = nome.trim().split(/\s+/);
  return ((p[0]?.[0] ?? "") + (p.length > 1 ? (p[p.length - 1][0] ?? "") : "")).toUpperCase() || "?";
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const sessao = useSessao();
  const router = useRouter();
  const path = usePathname();
  const [menu, setMenu] = useState(false);
  const instalar = useInstalar();

  useEffect(() => {
    if (sessao === null) router.replace("/entrar");
  }, [sessao, router]);

  // token vencido ou revogado (ex.: senha trocada em outro aparelho): sai e avisa no login
  useEffect(() => {
    const expirou = () => {
      gravarAvisoEntrada("Sua sessão expirou. Entre de novo.");
      limparSessao();
      router.replace("/entrar");
    };
    window.addEventListener(SESSAO_EXPIRADA, expirou);
    return () => window.removeEventListener(SESSAO_EXPIRADA, expirou);
  }, [router]);

  // fecha o menu da conta ao trocar de tela
  const [pathMenu, setPathMenu] = useState(path);
  if (pathMenu !== path) {
    setPathMenu(path);
    setMenu(false);
  }

  // sempre renderiza {children} (validação de navegação instantânea do Next); só a parte da conta espera a sessão
  async function sair() {
    const token = sessao?.token;
    limparSessao();
    if (token) await api.sair(token).catch(() => undefined);
    router.replace("/entrar");
  }

  const atual = (href: string) => (path?.startsWith(href) ? "page" : undefined);

  return (
    <>
      <div className="app">
        <aside className="side">
          <div className="side-in">
            <Logo />
            <nav className="nav" aria-label="Telas">
              {TELAS.map((t) => (
                <Link key={t.href} href={t.href} aria-current={atual(t.href)}>
                  <Icon id={t.icone} />
                  {t.nome}
                </Link>
              ))}
            </nav>
            {sessao && (
              <div className="side-user" data-atual={atual("/conta") ? "" : undefined}>
                <Link href="/conta" className="side-user-link" aria-label={`Minha conta: ${sessao.usuario.nome}`}>
                  <div className="avatar">{iniciais(sessao.usuario.nome)}</div>
                  <div>
                    <b>{sessao.usuario.nome}</b>
                    <span>{sessao.usuario.demo ? "só leitura" : sessao.usuario.email}</span>
                  </div>
                </Link>
                <button type="button" className="icon-btn" onClick={sair} aria-label="Sair">
                  <Icon id="i-logout" size={17} />
                </button>
              </div>
            )}
            {instalar && (
              <button type="button" className="btn btn-ghost btn-instalar" onClick={() => void instalar()}>
                <Icon id="i-download" size={16} />
                Instalar o app
              </button>
            )}
            <div className="side-foot">
              <b>Projeto de portfólio.</b>
              <br />
              Lojas, cupons e valores de exemplo são fictícios. Impostos são estimativas.
            </div>
          </div>
        </aside>

        <div className="main">
          <header className="mtop">
            <Logo />
            {sessao && (
              <div className="acc">
                <button type="button" className="avatar" aria-expanded={menu} aria-label={`Conta de ${sessao.usuario.nome}`} onClick={() => setMenu((m) => !m)}>
                  {iniciais(sessao.usuario.nome)}
                </button>
                {menu && (
                  <div className="acc-menu">
                    <b>{sessao.usuario.nome}</b>
                    <span>{sessao.usuario.demo ? "só leitura" : sessao.usuario.email}</span>
                    <Link href="/conta" className="btn btn-ghost">
                      <Icon id="i-user" size={16} />
                      Minha conta
                    </Link>
                    {instalar && (
                      <button type="button" className="btn btn-ghost" onClick={() => void instalar()}>
                        <Icon id="i-download" size={16} />
                        Instalar o app
                      </button>
                    )}
                    <button type="button" className="btn btn-ghost" onClick={sair}>
                      <Icon id="i-logout" size={16} />
                      Sair
                    </button>
                  </div>
                )}
              </div>
            )}
          </header>
          <div className="content">{children}</div>
        </div>
      </div>

      <nav className="tabbar" aria-label="Telas no celular">
        {TELAS.map((t) => (
          <Link key={t.href} href={t.href} aria-current={atual(t.href)}>
            <Icon id={t.icone} />
            {t.curto}
          </Link>
        ))}
      </nav>
    </>
  );
}
