/**
 * Implementação mock do contrato, no navegador. Mesmo formato do backend real:
 * trocar para o HTTP é só mudar NEXT_PUBLIC_API_MODE, sem tocar nas telas.
 * Contas criadas aqui ficam no localStorage deste navegador (só para demonstração).
 */
import { r2 } from "@/lib/format";
import { decodificar } from "@/lib/chave";
import { CHAVE_GIRASSOL, EMPRESAS, EXEMPLO_ID, GASTOS_DEMO, NOTAS_DEMO, notaExemplo } from "./fixtures";
import { csvNotas } from "@/lib/csv";
import { aplicarCorrecoes, chaveRegra, type CorrecaoGuardada } from "./mock-correcao";
import { lerExemploMock, listaExemplos } from "./mock-exemplos";
import { gastosDeResumos } from "./resumo";
import { ApiError, type Conta, type CorrecaoItem, type FiltroNotas, type Gastos, type NcmOpcao, type NotaResultado, type NotaResumo, type NotinhaApi, type Regime, type Sessao, type Usuario } from "./types";

const DB_KEY = "notinha.mock.db";

/** recorte da tabela oficial (capítulos de varejo), carregado só quando alguém busca */
let ncmCache: Promise<NcmOpcao[]> | null = null;
const tabelaNcm = () => (ncmCache ??= import("./ncm-varejo.json").then((m) => m.default as NcmOpcao[]));
const DEMO: Usuario = { id: "demo", nome: "Visitante", email: "demo@notinha.app", demo: true };

interface ContaMock {
  usuario: Usuario;
  senhaHash: string;
  notas: string[];
  criado_em?: string;
  /** data de emissão de cada nota lida (no mock todas são o mesmo cupom) */
  datas?: Record<string, string>;
  /** correções por nota e número do item */
  correcoes?: Record<string, Record<number, CorrecaoGuardada>>;
  /** regra aprendida: descrição do cupom normalizada -> correção */
  regras?: Record<string, CorrecaoItem>;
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
function salvarLeitura(token: string, regime?: Regime): NotaResultado {
  const { conta, db } = exigirEscrita(token);
  const id = `nota-${crypto.randomUUID().slice(0, 8)}`;
  const c = conta!;
  c.notas.unshift(id);
  (c.datas ??= {})[id] = agoraSp();
  // regras aprendidas valem para as notas novas, como no backend
  const base = notaExemplo(id, regime);
  const herdadas: Record<number, CorrecaoGuardada> = {};
  for (const it of base.nota.itens) {
    const regra = c.regras?.[chaveRegra(it.descricao)];
    if (regra) herdadas[it.numero] = { ...regra, de_regra: true };
  }
  if (Object.keys(herdadas).length) (c.correcoes ??= {})[id] = herdadas;
  gravarDb(db);
  return notaDaConta(c, id, regime);
}

/** "2026-12-21T18:05:00-03:00": agora, no fuso de São Paulo */
function agoraSp(): string {
  const d = new Date(Date.now() - 3 * 3600_000);
  return d.toISOString().slice(0, 19) + "-03:00";
}

/** A nota de uma conta do mock: o cupom de exemplo com a data e as correções dela. */
function notaDaConta(conta: ContaMock, id: string, regime?: Regime): NotaResultado {
  const base = notaExemplo(id, regime);
  const data = conta.datas?.[id];
  const datada = data ? { ...base, criado_em: data, nota: { ...base.nota, data_emissao: data } } : base;
  return aplicarCorrecoes(datada, conta.correcoes?.[id]);
}

/** Na demo, cada nota da lista abre o cupom de exemplo com a loja e a data dela. */
function notaDemo(id: string, regime?: Regime): NotaResultado | null {
  const r = NOTAS_DEMO.find((n) => String(n.id) === id);
  if (!r) return null;
  const base = notaExemplo(id, regime);
  if (id === EXEMPLO_ID) return base;
  return { ...base, criado_em: r.data_emissao, nota: { ...base.nota, data_emissao: r.data_emissao, emitente: { ...base.nota.emitente, nome: r.loja } } };
}

const diaDe = (iso: string) => iso.slice(0, 10);

function filtrar(notas: NotaResumo[], f: FiltroNotas, itensDe: (n: NotaResumo) => { nome?: string | null; descricao: string }[]) {
  if (f.de && !/^\d{4}-\d{2}-\d{2}$/.test(f.de)) throw new ApiError(422, "Data inicial mal formada (use AAAA-MM-DD).");
  if (f.ate && !/^\d{4}-\d{2}-\d{2}$/.test(f.ate)) throw new ApiError(422, "Data final mal formada (use AAAA-MM-DD).");
  if (f.de && f.ate && f.de > f.ate) throw new ApiError(422, "A data inicial é depois da final.");
  const termo = normalizar(f.busca ?? "");
  return notas.filter((n) => {
    const d = diaDe(n.data_emissao);
    if (f.de && d < f.de) return false;
    if (f.ate && d > f.ate) return false;
    if (!termo) return true;
    if (normalizar(n.loja).includes(termo)) return true;
    return itensDe(n).some((i) => normalizar(`${i.nome ?? ""} ${i.descricao}`).includes(termo));
  });
}

function resumo(n: NotaResultado): NotaResumo {
  return {
    id: n.id ?? EXEMPLO_ID,
    loja: n.nota.emitente.nome ?? "Loja",
    data_emissao: n.nota.data_emissao ?? "",
    qtd_itens: n.nota.itens.length,
    total: n.nota.total ?? "0",
    ficticia: n.ficticia,
    origem: n.origem,
  };
}

function gastosDaConta(conta: ContaMock | undefined, mes?: string): Gastos {
  const todas = (conta?.notas ?? []).map((id) => notaDaConta(conta!, id));
  const base = gastosDeResumos(todas.map(resumo), new Date(), mes);
  const notas = todas.filter((n) => (n.nota.data_emissao ?? "").startsWith(base.mes));
  const total = r2(notas.reduce((s, n) => s + Number(n.nota.total), 0));
  const porCat = new Map<string, number>();
  for (const n of notas) {
    for (const it of n.nota.itens) {
      const cat = it.categoria ?? "outros";
      porCat.set(cat, r2((porCat.get(cat) ?? 0) + Number(it.valor_total)));
    }
  }
  return {
    ...base,
    total: total.toFixed(2),
    imposto_federal_estimado: r2(notas.reduce((s, n) => s + Number(n.impostos?.total_hoje ?? 0), 0)).toFixed(2),
    categorias: [...porCat].map(([categoria, t]) => ({ categoria: categoria as Gastos["categorias"][number]["categoria"], total: t.toFixed(2), variacao_pct: "0" })),
    fora_dos_itens: r2(total - [...porCat.values()].reduce((s, v) => s + v, 0)).toFixed(2),
  };
}

/**
 * Demo em meses passados: as notas fictícias só têm o total, então categorias e imposto
 * seguem a mesma proporção do cupom de exemplo (fictício, mas coerente com os totais).
 */
function gastosDemo(mes: string): Gastos {
  const base = gastosDeResumos(NOTAS_DEMO, new Date(), mes);
  const ex = notaExemplo(EXEMPLO_ID);
  const exTotal = Number(ex.nota.total);
  const parte = new Map<string, number>();
  for (const it of ex.nota.itens) parte.set(it.categoria ?? "outros", (parte.get(it.categoria ?? "outros") ?? 0) + Number(it.valor_total) / exTotal);
  const total = Number(base.total);
  const fatia = (m: string) => {
    const t = NOTAS_DEMO.filter((n) => n.data_emissao.startsWith(m)).reduce((s, n) => s + Number(n.total), 0);
    return (c: string) => t * (parte.get(c) ?? 0);
  };
  const deste = fatia(base.mes);
  const anterior = fatia(somarMesIso(base.mes, -1));
  return {
    ...base,
    imposto_federal_estimado: r2(total * (Number(ex.impostos?.total_hoje ?? 0) / exTotal)).toFixed(2),
    categorias: total
      ? [...parte.keys()].map((c) => {
          const v = deste(c);
          const a = anterior(c);
          return { categoria: c as Gastos["categorias"][number]["categoria"], total: r2(v).toFixed(2), variacao_pct: (a ? r2((v / a - 1) * 100) : 0).toFixed(2) };
        })
      : [],
  };
}

function somarMesIso(mes: string, n: number) {
  const [a, m] = mes.split("-").map(Number);
  const d = new Date(Date.UTC(a, m - 1 + n, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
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

  async lerFoto(token, _f, regime) {
    await espera(600);
    return salvarLeitura(token, regime);
  },

  async lerXml(token, _f, regime) {
    await espera(400);
    return salvarLeitura(token, regime);
  },

  async lerQr(token, url, regime) {
    await espera(400);
    exigirEscrita(token);
    if (!/sefaz\.rs\.gov\.br|svrs\.rs\.gov\.br/i.test(url)) {
      throw new ApiError(422, "Por enquanto só lemos o link da NFC-e do RS (SVRS). Para outros estados, envie a foto do cupom.");
    }
    return salvarLeitura(token, regime);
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

  async listarNotas(token, filtro = {}) {
    await espera(150);
    const { usuario, conta } = quem(token);
    const todas = usuario.demo ? NOTAS_DEMO : (conta?.notas ?? []).map((id) => resumo(notaDaConta(conta!, id)));
    // as notas do mock são o cupom de exemplo: a busca também olha os itens dele
    const achadas = filtrar(todas, filtro, (n) => (usuario.demo ? notaDemo(String(n.id))! : notaDaConta(conta!, String(n.id))).nota.itens);
    const offset = filtro.offset ?? 0;
    return { notas: achadas.slice(offset, offset + (filtro.limite ?? 50)), total: achadas.length };
  },

  async exportarNotasCsv(token, filtro = {}) {
    await espera(200);
    const { usuario, conta } = quem(token);
    const { notas } = await mockApi.listarNotas(token, { ...filtro, limite: 5000, offset: 0 });
    return csvNotas(notas.map((n) => (usuario.demo ? notaDemo(String(n.id))! : notaDaConta(conta!, String(n.id)))));
  },

  async excluirNota(token, id) {
    // grava antes da espera simulada, como um servidor que já recebeu o pedido: recarregar a página não desfaz
    const { conta, db } = exigirEscrita(token);
    const antes = conta!.notas.length;
    conta!.notas = conta!.notas.filter((n) => n !== String(id));
    if (conta!.notas.length === antes) throw new ApiError(404, "Nota não encontrada.");
    delete conta!.datas?.[String(id)];
    delete conta!.correcoes?.[String(id)];
    gravarDb(db);
    await espera(150);
  },

  async obterNota(token, idBruto, regime: Regime = "lucro_real") {
    await espera(120);
    const id = String(idBruto);
    const { usuario, conta } = quem(token);
    if (usuario.demo) {
      const n = notaDemo(id, regime);
      if (!n) throw new ApiError(404, "Nota não encontrada.");
      return n;
    }
    if (!conta?.notas.includes(id)) throw new ApiError(404, "Nota não encontrada.");
    return notaDaConta(conta, id, regime);
  },

  async corrigirItem(token, idBruto, numero, correcao) {
    await espera(300);
    const id = String(idBruto);
    const { conta, db } = exigirEscrita(token);
    const c = conta!;
    if (!c.notas.includes(id)) throw new ApiError(404, "Nota não encontrada.");
    const nota = notaDaConta(c, id);
    const item = nota.nota.itens.find((i) => i.numero === numero);
    if (!item) throw new ApiError(404, `A nota não tem item ${numero}.`);
    const limpa: CorrecaoItem = {};
    if (correcao.nome !== undefined) limpa.nome = correcao.nome.trim().slice(0, 80) || item.nome || undefined;
    if (correcao.categoria !== undefined) limpa.categoria = correcao.categoria;
    if (correcao.ncm !== undefined) {
      const ncm = correcao.ncm.replace(/\D/g, "");
      if (ncm.length !== 8) throw new ApiError(422, "O NCM tem 8 dígitos.");
      if (!(await tabelaNcm()).some((n) => n.ncm === ncm)) throw new ApiError(422, `O NCM ${ncm} não existe na tabela oficial.`);
      limpa.ncm = ncm;
    }
    if (!Object.keys(limpa).length) throw new ApiError(422, "Informe ncm, c_class_trib, categoria ou nome.");
    const porNota = ((c.correcoes ??= {})[id] ??= {});
    const anterior = porNota[numero] ?? {};
    porNota[numero] = { ...anterior, ...limpa, de_regra: false };
    const { de_regra: _r, ...regra } = porNota[numero];
    void _r;
    (c.regras ??= {})[chaveRegra(item.descricao)] = regra;
    gravarDb(db);
    return notaDaConta(c, id, nota.impostos?.premissas.regime);
  },

  async buscarNcm(_token, busca) {
    await espera(120);
    const t = busca.trim();
    if (t.length < 2) throw new ApiError(422, "Digite pelo menos 2 caracteres.");
    const tabela = await tabelaNcm();
    const dig = t.replace(/[.\s]/g, "");
    if (/^\d+$/.test(dig)) return tabela.filter((n) => n.ncm.startsWith(dig)).slice(0, 20);
    const palavras = normalizar(t).split(/\s+/);
    const achados = tabela.filter((n) => palavras.every((p) => normalizar(`${n.descricao} ${n.caminho ?? ""}`).includes(p)));
    // folha primeiro: quem tem a palavra na descrição vem antes de quem só tem no caminho
    const naFolha = (n: NcmOpcao) => palavras.every((p) => normalizar(n.descricao).includes(p));
    return [...achados.filter(naFolha), ...achados.filter((n) => !naFolha(n))].slice(0, 20);
  },

  async gastos(token, mes) {
    await espera(200);
    const { usuario, conta } = quem(token);
    if (mes && !/^\d{4}-(0[1-9]|1[0-2])$/.test(mes)) throw new ApiError(422, "Mês inválido (use AAAA-MM).");
    if (usuario.demo) return !mes || mes === GASTOS_DEMO.mes ? GASTOS_DEMO : gastosDemo(mes);
    return gastosDaConta(conta, mes);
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
