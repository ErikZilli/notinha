/**
 * Implementação mock do contrato, no navegador. Mesmo formato do backend real:
 * trocar para o HTTP é só mudar NEXT_PUBLIC_API_MODE, sem tocar nas telas.
 * Contas criadas aqui ficam no localStorage deste navegador (só para demonstração).
 */
import { r2 } from "@/lib/format";
import { decodificar } from "@/lib/chave";
import { CHAVE_GIRASSOL, EMPRESAS, EXEMPLO_ID, GASTOS_DEMO, NOTAS_DEMO, acumular, notaExemplo } from "./fixtures";
import { lerExemploMock, listaExemplos } from "./mock-exemplos";
import { ApiError, type Conta, type Gastos, type NotaResultado, type NotaResumo, type NotinhaApi, type Regime, type Sessao, type Usuario } from "./types";

const DB_KEY = "notinha.mock.db";
const DEMO: Usuario = { id: "demo", nome: "Visitante", email: "demo@notinha.app", demo: true };

interface ContaMock {
  usuario: Usuario;
  senhaHash: string;
  notas: string[];
  criado_em?: string;
}
interface DbMock {
  contas: Record<string, ContaMock>;
  tokens: Record<string, string>;
}

function lerDb(): DbMock {
  try {
    const raw = localStorage.getItem(DB_KEY);
    if (raw) return JSON.parse(raw) as DbMock;
  } catch {
    /* db corrompido: começa de novo */
  }
  return { contas: {}, tokens: {} };
}
const gravarDb = (db: DbMock) => localStorage.setItem(DB_KEY, JSON.stringify(db));

const espera = (ms = 250) => new Promise((r) => setTimeout(r, ms));

async function hash(texto: string): Promise<string> {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(texto));
  return Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, "0")).join("");
}

function novoToken(db: DbMock, email: string): string {
  const token = crypto.randomUUID();
  db.tokens[token] = email;
  return token;
}

function quem(token: string): { usuario: Usuario; conta?: ContaMock; db: DbMock } {
  const db = lerDb();
  if (token === "demo-token") return { usuario: DEMO, db };
  const email = db.tokens[token];
  const conta = email ? db.contas[email] : undefined;
  if (!conta) throw new ApiError(401, "Sessão expirada. Entre de novo.");
  return { usuario: conta.usuario, conta, db };
}

const normalizar = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();

function exigirEscritaConta(token: string) {
  const q = quem(token);
  if (q.usuario.demo || !q.conta) throw new ApiError(403, "A conta de demonstração não pode ser alterada. Crie sua conta grátis para editar seus dados.");
  return { ...q, conta: q.conta };
}

function exigirEscrita(token: string) {
  const q = quem(token);
  if (q.usuario.demo) {
    throw new ApiError(403, "A conta de demonstração é só leitura. Use a nota de exemplo ou crie uma conta para enviar as suas.");
  }
  return q;
}

/** No mock, qualquer leitura devolve a nota de exemplo (o provedor demo do backend faz o mesmo). */
function salvarLeitura(token: string): NotaResultado {
  const { conta, db } = exigirEscrita(token);
  const id = `nota-${crypto.randomUUID().slice(0, 8)}`;
  conta!.notas.unshift(id);
  gravarDb(db);
  return notaExemplo(id);
}

function resumo(n: NotaResultado): NotaResumo {
  return {
    id: n.id ?? EXEMPLO_ID,
    loja: n.nota.emitente.nome ?? "Loja",
    data_emissao: n.nota.data_emissao ?? "",
    qtd_itens: n.nota.itens.length,
    total: n.nota.total ?? "0",
    ficticia: n.ficticia,
  };
}

function gastosDaConta(ids: string[]): Gastos {
  const notas = ids.map((id) => notaExemplo(id));
  const total = r2(notas.reduce((s, n) => s + Number(n.nota.total), 0));
  const porCat = new Map<string, number>();
  for (const n of notas) {
    for (const it of n.nota.itens) {
      const cat = it.categoria ?? "outros";
      porCat.set(cat, r2((porCat.get(cat) ?? 0) + Number(it.valor_total)));
    }
  }
  return {
    mes: "2026-12",
    ate_dia: 21,
    total: total.toFixed(2),
    total_anterior_mesmo_periodo: "0",
    variacao_pct: "0",
    notas_lidas: notas.length,
    imposto_federal_estimado: r2(notas.reduce((s, n) => s + Number(n.impostos?.total_hoje ?? 0), 0)).toFixed(2),
    acumulado: { atual: acumular(notas.map((n) => [14, Number(n.nota.total)] as [number, number]), 21), anterior: [] },
    categorias: [...porCat].map(([categoria, t]) => ({ categoria: categoria as Gastos["categorias"][number]["categoria"], total: t.toFixed(2), variacao_pct: "0" })),
    precos: [],
    ultimas_notas: notas.slice(0, 4).map(resumo),
    dica: null,
  };
}

export const mockApi: NotinhaApi = {
  async cadastrar({ nome, email, senha }) {
    await espera();
    const e = email.trim().toLowerCase();
    if (!nome.trim() || !e.includes("@") || senha.length < 8) {
      throw new ApiError(422, "Preencha nome, um e-mail válido e uma senha com pelo menos 8 caracteres.");
    }
    const db = lerDb();
    if (db.contas[e]) throw new ApiError(409, "Já existe uma conta com esse e-mail.");
    const usuario: Usuario = { id: crypto.randomUUID(), nome: nome.trim(), email: e, demo: false };
    db.contas[e] = { usuario, senhaHash: await hash(senha), notas: [], criado_em: new Date().toISOString() };
    const token = novoToken(db, e);
    gravarDb(db);
    return { token, usuario };
  },

  async entrar({ email, senha }) {
    await espera();
    const e = email.trim().toLowerCase();
    const db = lerDb();
    const conta = db.contas[e];
    if (!conta || conta.senhaHash !== (await hash(senha))) throw new ApiError(401, "E-mail ou senha incorretos.");
    const token = novoToken(db, e);
    gravarDb(db);
    return { token, usuario: conta.usuario };
  },

  async entrarDemo(): Promise<Sessao> {
    await espera(150);
    return { token: "demo-token", usuario: DEMO };
  },

  async sair(token) {
    const db = lerDb();
    delete db.tokens[token];
    gravarDb(db);
  },

  async lerFoto(token) {
    await espera(600);
    return salvarLeitura(token);
  },

  async lerXml(token) {
    await espera(400);
    return salvarLeitura(token);
  },

  async lerQr(token, url) {
    await espera(400);
    exigirEscrita(token);
    if (!/sefaz\.rs\.gov\.br|svrs\.rs\.gov\.br/i.test(url)) {
      throw new ApiError(422, "Por enquanto só lemos o link da NFC-e do RS (SVRS). Para outros estados, envie a foto do cupom.");
    }
    return salvarLeitura(token);
  },

  async lerChave(token, texto, regime) {
    await espera(500);
    quem(token);
    const info = decodificar(texto);
    if (!info) throw new ApiError(422, "Chave de acesso inválida: a chave precisa ter 44 dígitos.");
    if (!info.dv_valido) throw new ApiError(422, "Chave de acesso inválida: dígito verificador não confere.");
    const empresa = EMPRESAS[info.cnpj];
    if (info.modelo === "65" && info.uf === "RS" && info.chave === CHAVE_GIRASSOL) {
      // no mock só a chave do cupom de exemplo "existe" no SVRS
      return { ...notaExemplo(EXEMPLO_ID, regime), id: null, chave_info: info };
    }
    const avisos = empresa ? [] : ["Não consegui buscar a empresa pelo CNPJ agora."];
    avisos.push(
      `A chave mostra uma ${info.tipo_documento} de ${info.uf ?? info.codigo_uf} emitida em ${info.ano_mes.slice(5)}/${info.ano_mes.slice(0, 4)}. Os itens só aparecem com a foto do cupom ou o XML: envie um dos dois.`,
    );
    return {
      id: null,
      criado_em: new Date().toISOString(),
      status: "parcial",
      ficticia: true,
      nota: {
        origem: "chave",
        modelo: info.modelo === "55" || info.modelo === "65" ? info.modelo : null,
        chave: info.chave,
        uf: info.uf,
        numero: info.numero,
        serie: info.serie,
        emitente: { cnpj: info.cnpj, nome: empresa?.nome ?? null, uf: info.uf, endereco: empresa?.endereco ?? null },
        itens: [],
        avisos,
      },
      impostos: null,
      chave_info: info,
    };
  },

  async lerExemplo(token, regime) {
    await espera(150);
    quem(token);
    // como no backend: a nota de exemplo não é gravada, por isso vem sem id
    return { ...notaExemplo(EXEMPLO_ID, regime), id: null };
  },

  async listarNotas(token, busca) {
    await espera(150);
    const { usuario, conta } = quem(token);
    const todas = usuario.demo ? NOTAS_DEMO : (conta?.notas ?? []).map((id) => resumo(notaExemplo(id)));
    const termo = normalizar(busca ?? "");
    if (!termo) return todas;
    return todas.filter((n) => {
      if (normalizar(n.loja).includes(termo)) return true;
      // as notas do mock são todas o cupom de exemplo: busca também nos itens dele
      const itens = n.id === EXEMPLO_ID || !usuario.demo ? notaExemplo(String(n.id)).nota.itens : [];
      return itens.some((i) => normalizar(`${i.nome ?? ""} ${i.descricao}`).includes(termo));
    });
  },

  async excluirNota(token, id) {
    await espera(150);
    const { conta, db } = exigirEscrita(token);
    const antes = conta!.notas.length;
    conta!.notas = conta!.notas.filter((n) => n !== String(id));
    if (conta!.notas.length === antes) throw new ApiError(404, "Nota não encontrada.");
    gravarDb(db);
  },

  async obterNota(token, idBruto, regime: Regime = "lucro_real") {
    await espera(120);
    const id = String(idBruto);
    const { usuario, conta } = quem(token);
    const minha = usuario.demo ? id === EXEMPLO_ID : (conta?.notas.includes(id) ?? false) || id === EXEMPLO_ID;
    if (!minha) throw new ApiError(404, "Nota não encontrada.");
    return notaExemplo(id, regime);
  },

  async gastos(token) {
    await espera(200);
    const { usuario, conta } = quem(token);
    return usuario.demo ? GASTOS_DEMO : gastosDaConta(conta?.notas ?? []);
  },

  async obterConta(token): Promise<Conta> {
    await espera(150);
    const { usuario, conta } = quem(token);
    if (usuario.demo) return { ...usuario, criado_em: "2026-12-01T00:00:00-03:00", total_notas: NOTAS_DEMO.length };
    return { ...usuario, criado_em: conta?.criado_em ?? new Date().toISOString(), total_notas: conta?.notas.length ?? 0 };
  },

  async atualizarConta(token, { nome, email, senha_atual }) {
    await espera();
    const { conta, db } = exigirEscritaConta(token);
    const novoEmail = email?.trim().toLowerCase();
    const emailAntigo = conta.usuario.email;
    if (nome !== undefined) {
      if (!nome.trim()) throw new ApiError(422, "O nome não pode ficar vazio.");
      conta.usuario.nome = nome.trim();
    }
    if (novoEmail && novoEmail !== emailAntigo) {
      if (!novoEmail.includes("@")) throw new ApiError(422, "Informe um e-mail válido.");
      if (!senha_atual) throw new ApiError(422, "Para trocar o e-mail, confirme a senha atual.");
      if ((await hash(senha_atual)) !== conta.senhaHash) throw new ApiError(401, "A senha atual não confere.");
      if (db.contas[novoEmail]) throw new ApiError(409, "Já existe uma conta com esse e-mail.");
      conta.usuario.email = novoEmail;
      delete db.contas[emailAntigo];
      db.contas[novoEmail] = conta;
      for (const [t, e] of Object.entries(db.tokens)) if (e === emailAntigo) db.tokens[t] = novoEmail;
    }
    gravarDb(db);
    return conta.usuario;
  },

  async trocarSenha(token, { senha_atual, senha_nova }) {
    await espera();
    const { conta, db } = exigirEscritaConta(token);
    if ((await hash(senha_atual)) !== conta.senhaHash) throw new ApiError(401, "A senha atual não confere.");
    if (senha_nova.length < 8) throw new ApiError(422, "A senha nova precisa ter pelo menos 8 caracteres.");
    conta.senhaHash = await hash(senha_nova);
    // como no backend: todas as sessões antigas (inclusive esta) param de valer
    for (const [t, e] of Object.entries(db.tokens)) if (e === conta.usuario.email) delete db.tokens[t];
    const novo = novoToken(db, conta.usuario.email);
    gravarDb(db);
    return { token: novo, usuario: conta.usuario };
  },

  async excluirConta(token, senha) {
    await espera();
    const { conta, db } = exigirEscritaConta(token);
    if ((await hash(senha)) !== conta.senhaHash) throw new ApiError(401, "A senha não confere.");
    const email = conta.usuario.email;
    delete db.contas[email];
    for (const [t, e] of Object.entries(db.tokens)) if (e === email) delete db.tokens[t];
    gravarDb(db);
  },

  async listarExemplos(token) {
    await espera(150);
    quem(token);
    return listaExemplos();
  },

  async lerExemploPublico(token, id, regime) {
    await espera(500);
    quem(token);
    const r = lerExemploMock(id, regime);
    if (!r) throw new ApiError(404, "Exemplo não encontrado.");
    return r;
  },
};
