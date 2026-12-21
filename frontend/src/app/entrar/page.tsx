"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { CatIcon, Icon, Logo } from "@/components/Icons";
import { api, ApiError, type Sessao } from "@/lib/api";
import { gravarSessao, limparAvisoEntrada, useAvisoEntrada, useSessao } from "@/lib/sessao";
import { AVISO_CADASTRO } from "@/lib/textos";

type Aba = "entrar" | "cadastro";

export default function Entrar() {
  const router = useRouter();
  const sessao = useSessao();
  const aviso = useAvisoEntrada();
  const [aba, setAba] = useState<Aba>("cadastro");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState<"form" | "demo" | null>(null);
  // a tela fica montada escondida depois do login (React Activity): limpar para não guardar a senha
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (sessao) router.replace("/ler");
  }, [sessao, router]);

  async function concluir(acao: () => Promise<Sessao>, tipo: "form" | "demo") {
    setErro(null);
    limparAvisoEntrada();
    setEnviando(tipo);
    try {
      gravarSessao(await acao());
      formRef.current?.reset();
      router.replace("/ler");
    } catch (e) {
      setErro(e instanceof ApiError ? e.message : "Algo deu errado. Tente de novo.");
    } finally {
      setEnviando(null);
    }
  }

  function enviar(ev: FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    const f = new FormData(ev.currentTarget);
    const email = String(f.get("email") ?? "");
    const senha = String(f.get("senha") ?? "");
    if (aba === "cadastro") {
      void concluir(() => api.cadastrar({ nome: String(f.get("nome") ?? ""), email, senha }), "form");
    } else {
      void concluir(() => api.entrar({ email, senha }), "form");
    }
  }

  function trocar(a: Aba) {
    setAba(a);
    setErro(null);
  }

  return (
    <main className="auth">
      <section className="auth-l" aria-label="Sobre o Notinha">
        <Logo />
        <div>
          <h1>
            Tire a foto do cupom. <em>A gente organiza.</em>
          </h1>
          <p>Itens, categorias, seus gastos do mês e quanto de imposto federal a compra paga hoje e pagaria em 2027.</p>
        </div>
        <ul className="auth-demo" aria-hidden="true">
          <li className="it">
            <CatIcon categoria="alimentos" />
            <div style={{ minWidth: 0 }}>
              <div className="it-n">Arroz branco tipo 1 (5 kg)</div>
              <div className="it-m">1 un. · Alimentos<span className="tg zero">cesta básica</span></div>
            </div>
            <div className="it-v">R$ 27,90<small>&nbsp;</small></div>
          </li>
          <li className="it">
            <CatIcon categoria="bebidas" />
            <div style={{ minWidth: 0 }}>
              <div className="it-n">Refrigerante de cola (2 L)</div>
              <div className="it-m">2 un. · Bebidas<span className="tg is">Imposto Seletivo</span></div>
            </div>
            <div className="it-v">R$ 21,98<small>2 x 10,99</small></div>
          </li>
          <li className="it">
            <CatIcon categoria="limpeza" />
            <div style={{ minWidth: 0 }}>
              <div className="it-n">Sabão em pó (1,6 kg)</div>
              <div className="it-m">1 un. · Limpeza</div>
            </div>
            <div className="it-v">R$ 22,90<small>&nbsp;</small></div>
          </li>
        </ul>
      </section>

      <section className="auth-r">
        <div className="auth-card">
          {aviso && (
            <div className="okmsg" role="status">
              <Icon id="i-check" size={17} />
              {aviso}
            </div>
          )}
          <h2>Comece por aqui</h2>
          <p>Teste em 1 clique ou crie uma conta. Cada pessoa vê só as próprias notas.</p>

          <button type="button" className="btn btn-lime btn-block demo-btn" onClick={() => concluir(api.entrarDemo, "demo")} disabled={enviando !== null}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
              Testar sem cadastro
              <Icon id="i-arrow" size={17} />
            </span>
            <small>conta de demonstração com notas de exemplo, em 1 clique</small>
          </button>

          <div className="or">ou use sua conta</div>

          <div className="tabs" role="tablist" aria-label="Entrar ou criar conta">
            <button type="button" role="tab" aria-selected={aba === "cadastro"} onClick={() => trocar("cadastro")}>
              Criar conta
            </button>
            <button type="button" role="tab" aria-selected={aba === "entrar"} onClick={() => trocar("entrar")}>
              Entrar
            </button>
          </div>

          <form ref={formRef} onSubmit={enviar}>
            {erro && (
              <div className="alert form-err" role="alert">
                <Icon id="i-alert" size={17} />
                {erro}
              </div>
            )}
            {aba === "cadastro" && (
              <div className="field">
                <label htmlFor="nome">Nome</label>
                <input id="nome" name="nome" autoComplete="name" required />
              </div>
            )}
            <div className="field">
              <label htmlFor="email">E-mail</label>
              <input id="email" name="email" type="email" autoComplete="email" required />
            </div>
            <div className="field">
              <label htmlFor="senha">Senha</label>
              <input
                id="senha"
                name="senha"
                type="password"
                minLength={aba === "cadastro" ? 8 : undefined}
                autoComplete={aba === "cadastro" ? "new-password" : "current-password"}
                required
              />
            </div>
            <button className="btn btn-primary btn-block" type="submit" disabled={enviando !== null}>
              {enviando === "form" && <span className="spin" style={{ borderColor: "rgba(255,255,255,.35)", borderTopColor: "#fff" }} />}
              {aba === "cadastro" ? "Criar conta" : "Entrar"}
            </button>
          </form>

          <div className="aviso" role="note">
            <Icon id="i-lock" size={17} />
            <span>{AVISO_CADASTRO}</span>
          </div>
        </div>
      </section>
    </main>
  );
}
