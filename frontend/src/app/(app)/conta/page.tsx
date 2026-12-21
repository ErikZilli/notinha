"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Icon } from "@/components/Icons";
import { api, ApiError, type Conta, type Sessao } from "@/lib/api";
import { fmtData } from "@/lib/format";
import { gravarAvisoEntrada, gravarSessao, limparSessao, useSessao } from "@/lib/sessao";
import { forcaSenha } from "@/lib/senha";

const msgErro = (e: unknown) => (e instanceof ApiError ? e.message : "Algo deu errado. Tente de novo.");

function Aviso({ tipo, children }: { tipo: "ok" | "erro"; children: ReactNode }) {
  return (
    <div className={tipo === "ok" ? "okmsg" : "alert form-err"} role={tipo === "ok" ? "status" : "alert"}>
      <Icon id={tipo === "ok" ? "i-check" : "i-alert"} size={17} />
      {children}
    </div>
  );
}

export default function MinhaConta() {
  const sessao = useSessao();
  const [conta, setConta] = useState<Conta | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const token = sessao?.token;

  useEffect(() => {
    if (!token) return;
    let vivo = true;
    api
      .obterConta(token)
      .then((c) => vivo && setConta(c))
      .catch((e: unknown) => vivo && setErro(msgErro(e)));
    return () => {
      vivo = false;
    };
  }, [token]);

  if (erro) {
    return (
      <section className="screen" aria-label="Minha conta">
        <Aviso tipo="erro">{erro}</Aviso>
      </section>
    );
  }
  // a tela fica montada entre logins (React Activity): só mostra a conta de quem está entrado
  if (!sessao || !conta || String(conta.id) !== String(sessao.usuario.id)) {
    return (
      <section className="screen carregando" aria-label="Minha conta" aria-busy="true">
        <span className="spin" /> Carregando sua conta...
      </section>
    );
  }
  return <Painel key={String(conta.id)} sessao={sessao} conta={conta} aoMudar={setConta} />;
}

function Painel({ sessao, conta, aoMudar }: { sessao: Sessao; conta: Conta; aoMudar: (c: Conta) => void }) {
  const router = useRouter();
  const demo = conta.demo;

  async function sair() {
    limparSessao();
    await api.sair(sessao.token).catch(() => undefined);
    router.replace("/entrar");
  }

  return (
    <section className="screen" aria-label="Minha conta">
      <div className="ph">
        <div>
          <div className="kick">Minha conta</div>
          <h1>{conta.nome}</h1>
          <p>
            Conta criada em {fmtData(conta.criado_em)} · {conta.total_notas} {conta.total_notas === 1 ? "nota" : "notas"}
          </p>
        </div>
        <button type="button" className="btn btn-ghost" onClick={sair}>
          <Icon id="i-logout" size={17} />
          Sair
        </button>
      </div>

      {demo && (
        <div className="aviso demo-aviso" role="note">
          <Icon id="i-lock" size={17} />
          <span>
            <b>Esta é a conta de demonstração.</b> Ela é a mesma para todos os visitantes, por isso nome, e-mail e senha não podem ser alterados e ela não pode
            ser excluída. Para testar estas opções, crie a sua conta (leva 10 segundos).
          </span>
          <button type="button" className="btn btn-primary" onClick={sair}>
            Criar minha conta
          </button>
        </div>
      )}

      <div className="conta-grid">
        <Dados sessao={sessao} conta={conta} demo={demo} aoMudar={aoMudar} />
        <TrocarSenha sessao={sessao} demo={demo} conta={conta} />
      </div>
      <ExcluirConta sessao={sessao} conta={conta} demo={demo} />
    </section>
  );
}

function Dados({ sessao, conta, demo, aoMudar }: { sessao: Sessao; conta: Conta; demo: boolean; aoMudar: (c: Conta) => void }) {
  const [nome, setNome] = useState(conta.nome);
  const [email, setEmail] = useState(conta.email);
  const [senha, setSenha] = useState("");
  const [estado, setEstado] = useState<{ tipo: "ok" | "erro"; msg: string } | null>(null);
  const [enviando, setEnviando] = useState(false);
  const mudouEmail = email.trim().toLowerCase() !== conta.email.toLowerCase();
  const mudouNome = nome.trim() !== conta.nome;

  async function salvar(ev: FormEvent) {
    ev.preventDefault();
    setEstado(null);
    setEnviando(true);
    try {
      const u = await api.atualizarConta(sessao.token, {
        ...(mudouNome ? { nome: nome.trim() } : {}),
        ...(mudouEmail ? { email: email.trim(), senha_atual: senha } : {}),
      });
      gravarSessao({ ...sessao, usuario: u });
      aoMudar({ ...conta, ...u });
      setSenha("");
      setEstado({ tipo: "ok", msg: mudouEmail ? "Dados salvos. Use o e-mail novo para entrar." : "Nome salvo." });
    } catch (e) {
      setEstado({ tipo: "erro", msg: msgErro(e) });
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form className="card" onSubmit={salvar} aria-labelledby="t-dados">
      <div className="card-t">
        <h2 id="t-dados">Seus dados</h2>
      </div>
      <fieldset disabled={demo || enviando}>
        {estado && <Aviso tipo={estado.tipo}>{estado.msg}</Aviso>}
        <div className="field">
          <label htmlFor="c-nome">Nome</label>
          <input id="c-nome" value={nome} onChange={(e) => setNome(e.target.value)} autoComplete="name" required />
        </div>
        <div className="field">
          <label htmlFor="c-email">E-mail</label>
          <input id="c-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
        </div>
        {mudouEmail && (
          <div className="field">
            <label htmlFor="c-email-senha">Senha atual (para confirmar o e-mail novo)</label>
            <input id="c-email-senha" type="password" value={senha} onChange={(e) => setSenha(e.target.value)} autoComplete="current-password" required />
          </div>
        )}
        <button className="btn btn-primary" type="submit" disabled={!mudouNome && !mudouEmail}>
          {enviando && <span className="spin spin-w" />}
          Salvar dados
        </button>
      </fieldset>
    </form>
  );
}

function TrocarSenha({ sessao, demo, conta }: { sessao: Sessao; demo: boolean; conta: Conta }) {
  const [atual, setAtual] = useState("");
  const [nova, setNova] = useState("");
  const [conf, setConf] = useState("");
  const [estado, setEstado] = useState<{ tipo: "ok" | "erro"; msg: string } | null>(null);
  const [enviando, setEnviando] = useState(false);
  const forca = forcaSenha(nova, [conta.nome, ...conta.nome.split(/\s+/), conta.email.split("@")[0]]);
  const diferente = conf.length > 0 && conf !== nova;
  const pronto = atual.length > 0 && nova.length >= 8 && conf === nova;

  async function trocar(ev: FormEvent) {
    ev.preventDefault();
    if (!pronto) return;
    setEstado(null);
    setEnviando(true);
    try {
      gravarSessao(await api.trocarSenha(sessao.token, { senha_atual: atual, senha_nova: nova }));
      setAtual("");
      setNova("");
      setConf("");
      setEstado({ tipo: "ok", msg: "Senha trocada. As sessões em outros aparelhos foram encerradas." });
    } catch (e) {
      setEstado({ tipo: "erro", msg: msgErro(e) });
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form className="card" onSubmit={trocar} aria-labelledby="t-senha">
      <div className="card-t">
        <h2 id="t-senha">Senha</h2>
      </div>
      <fieldset disabled={demo || enviando}>
        {estado && <Aviso tipo={estado.tipo}>{estado.msg}</Aviso>}
        <div className="field">
          <label htmlFor="s-atual">Senha atual</label>
          <input id="s-atual" type="password" value={atual} onChange={(e) => setAtual(e.target.value)} autoComplete="current-password" />
        </div>
        <div className="field">
          <label htmlFor="s-nova">Nova senha</label>
          <input id="s-nova" type="password" value={nova} onChange={(e) => setNova(e.target.value)} autoComplete="new-password" aria-describedby="s-forca" />
          <div className="forca" id="s-forca" data-nivel={forca.nivel} aria-live="polite">
            <div className="forca-bar" aria-hidden="true">
              {[1, 2, 3, 4].map((n) => (
                <i key={n} className={n <= forca.nivel ? "on" : undefined} />
              ))}
            </div>
            <span>
              {forca.rotulo && <b>{forca.rotulo}.</b>} {forca.dica}
            </span>
          </div>
        </div>
        <div className="field">
          <label htmlFor="s-conf">Confirmar nova senha</label>
          <input
            id="s-conf"
            type="password"
            value={conf}
            onChange={(e) => setConf(e.target.value)}
            autoComplete="new-password"
            aria-invalid={diferente}
            aria-describedby={diferente ? "s-conf-erro" : undefined}
          />
          {diferente && (
            <small id="s-conf-erro" className="campo-erro">
              As senhas não são iguais.
            </small>
          )}
        </div>
        <button className="btn btn-primary" type="submit" disabled={!pronto}>
          {enviando && <span className="spin spin-w" />}
          Trocar senha
        </button>
        <p className="sem-recuperacao">Esqueceu a senha? Nesta versão de demonstração não há recuperação por e-mail.</p>
      </fieldset>
    </form>
  );
}

function ExcluirConta({ sessao, conta, demo }: { sessao: Sessao; conta: Conta; demo: boolean }) {
  const router = useRouter();
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function excluir(ev: FormEvent) {
    ev.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await api.excluirConta(sessao.token, senha);
      gravarAvisoEntrada("Sua conta e suas notas foram excluídas.");
      limparSessao();
      router.replace("/entrar");
    } catch (e) {
      setErro(msgErro(e));
      setEnviando(false);
    }
  }

  return (
    <form className="card perigo" onSubmit={excluir} aria-labelledby="t-excluir">
      <div className="card-t">
        <h2 id="t-excluir">Excluir conta</h2>
      </div>
      <fieldset disabled={demo || enviando}>
        <p className="perigo-txt">
          {conta.total_notas === 0 ? (
            <>Apaga a sua conta. Você ainda não tem notas salvas.</>
          ) : (
            <>
              Apaga a sua conta e <b>{conta.total_notas === 1 ? "a nota" : `as ${conta.total_notas} notas`}</b> lidas por ela.
            </>
          )}{" "}
          Não dá para desfazer. Para confirmar, digite a sua senha.
        </p>
        {erro && <Aviso tipo="erro">{erro}</Aviso>}
        <div className="perigo-row">
          <div className="field">
            <label htmlFor="x-senha">Sua senha, para confirmar</label>
            <input id="x-senha" type="password" value={senha} onChange={(e) => setSenha(e.target.value)} autoComplete="current-password" />
          </div>
          <button className="btn btn-danger" type="submit" disabled={!senha}>
            <Icon id="i-trash" size={17} />
            Excluir conta e notas
          </button>
        </div>
      </fieldset>
    </form>
  );
}
