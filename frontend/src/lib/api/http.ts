/** Implementação real do contrato: chama o FastAPI do backend. */
import { gastosDeResumos } from "./resumo";
import { ApiError, type FiltroNotas, type Gastos, type NotaResultado, type NotaResumo, type NotinhaApi, type Regime } from "./types";

const BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

async function chamar<T>(caminho: string, init: RequestInit & { token?: string } = {}): Promise<T> {
  const resp = await pedir(caminho, init);
  if (resp.status === 204) return undefined as T;
  return (await resp.json()) as T;
}

/** fetch com token e erro RFC 7807; devolve a resposta para quem precisa de header ou blob */
async function pedir(caminho: string, init: RequestInit & { token?: string } = {}): Promise<Response> {
  const { token, headers, ...resto } = init;
  const h = new Headers(headers);
  if (token) h.set("Authorization", `Bearer ${token}`);
  if (resto.body && !(resto.body instanceof FormData)) h.set("Content-Type", "application/json");

  let resp: Response;
  try {
    resp = await fetch(`${BASE}${caminho}`, { ...resto, headers: h });
  } catch {
    throw new ApiError(0, "Não consegui falar com o servidor. Confira se o backend está rodando.");
  }
  if (!resp.ok) {
    let detalhe = `Erro ${resp.status}`;
    try {
      const corpo = (await resp.json()) as { detail?: unknown };
      if (typeof corpo.detail === "string") detalhe = corpo.detail;
      else if (Array.isArray(corpo.detail)) detalhe = "Confira os dados enviados.";
    } catch {
      /* corpo sem JSON */
    }
    throw new ApiError(resp.status, detalhe);
  }
  return resp;
}

function filtroQs(f: FiltroNotas = {}) {
  const p = new URLSearchParams();
  if (f.busca?.trim()) p.set("busca", f.busca.trim());
  if (f.de) p.set("de", f.de);
  if (f.ate) p.set("ate", f.ate);
  if (f.limite != null) p.set("limite", String(f.limite));
  if (f.offset) p.set("offset", String(f.offset));
  const t = p.toString();
  return t ? `?${t}` : "";
}

const qs = (regime?: Regime) => (regime ? `?regime=${regime}` : "");
const json = (corpo: unknown) => JSON.stringify(corpo);
function arquivo(f: File) {
  const fd = new FormData();
  fd.append("arquivo", f);
  return fd;
}

export const httpApi: NotinhaApi = {
  cadastrar: (dados) => chamar("/auth/cadastro", { method: "POST", body: json(dados) }),
  entrar: (dados) => chamar("/auth/login", { method: "POST", body: json(dados) }),
  entrarDemo: () => chamar("/auth/demo", { method: "POST" }),
  sair: (token) => chamar("/auth/sair", { method: "POST", token }),

  lerFoto: (token, f, regime) => chamar(`/notas/foto${qs(regime)}`, { method: "POST", body: arquivo(f), token }),
  lerXml: (token, f, regime) => chamar(`/notas/xml${qs(regime)}`, { method: "POST", body: arquivo(f), token }),
  lerQr: (token, url, regime) => chamar("/notas/qr", { method: "POST", body: json({ url, regime }), token }),
  lerChave: (token, chave, regime) => chamar("/notas/chave", { method: "POST", body: json({ chave, regime }), token }),
  lerExemplo: (token, regime) => chamar(`/notas/exemplo${qs(regime)}`, { method: "POST", token }),
  async listarNotas(token, filtro) {
    const resp = await pedir(`/notas${filtroQs(filtro)}`, { token });
    const notas = (await resp.json()) as NotaResumo[];
    const total = Number(resp.headers.get("X-Total-Count"));
    return { notas, total: Number.isFinite(total) && resp.headers.has("X-Total-Count") ? total : notas.length };
  },
  async exportarNotasCsv(token, filtro) {
    const { limite: _l, offset: _o, ...resto } = filtro ?? {};
    void _l;
    void _o;
    return (await pedir(`/notas.csv${filtroQs(resto)}`, { token })).blob();
  },
  corrigirItem: (token, id, numero, correcao) =>
    chamar(`/notas/${encodeURIComponent(String(id))}/itens/${numero}`, { method: "PATCH", body: json(correcao), token }),
  buscarNcm: (token, busca) => chamar(`/ncm?busca=${encodeURIComponent(busca.trim())}&limite=20`, { token }),
  // keepalive: a exclusão adiada (desfazer) pode sair quando a pessoa já está fechando a aba
  excluirNota: (token, id) => chamar(`/notas/${encodeURIComponent(String(id))}`, { method: "DELETE", token, keepalive: true }),
  obterNota: (token, id, regime?: Regime) =>
    chamar(`/notas/${encodeURIComponent(String(id))}${qs(regime)}`, { token }),

  obterConta: (token) => chamar("/conta", { token }),
  atualizarConta: (token, dados) => chamar("/conta", { method: "PATCH", body: json(dados), token }),
  trocarSenha: (token, dados) => chamar("/conta/senha", { method: "PUT", body: json(dados), token }),
  excluirConta: (token, senha) => chamar("/conta", { method: "DELETE", body: json({ senha }), token }),

  listarExemplos: (token) => chamar("/exemplos", { token }),
  async lerExemploPublico(token, id, regime) {
    const r = await chamar<NotaResultado>(`/exemplos/${encodeURIComponent(id)}/ler${qs(regime)}`, { method: "POST", token });
    return { ...r, exemplo_publico: id };
  },

  async gastos(token, mes) {
    try {
      return await chamar<Gastos>(`/gastos${mes ? `?mes=${mes}` : ""}`, { token });
    } catch (e) {
      // GET /gastos ainda não existe no backend: monta o básico a partir da lista de notas
      if (e instanceof ApiError && (e.status === 404 || e.status === 405)) {
        return gastosDeResumos(await chamar<NotaResumo[]>("/notas?limite=200", { token }), new Date(), mes);
      }
      throw e;
    }
  },
};
