import { httpApi } from "./http";
import { mockApi } from "./mock";
import { ApiError, type NotinhaApi } from "./types";

/**
 * NEXT_PUBLIC_API_MODE:
 * - `mock` (padrão): tudo no navegador, com os dados fictícios do mockup.
 * - `http`: backend real em NEXT_PUBLIC_API_URL (padrão http://localhost:8000).
 */
export const API_MODE: "mock" | "http" = process.env.NEXT_PUBLIC_API_MODE === "http" ? "http" : "mock";

export const SESSAO_EXPIRADA = "notinha:sessao-expirada";

/** Nestes, 401 quer dizer senha errada, não sessão vencida. */
const SEM_VIGIA = new Set(["cadastrar", "entrar", "entrarDemo", "sair", "atualizarConta", "trocarSenha", "excluirConta"]);

/** Qualquer 401 com sessão avisa o app, que sai e volta para o login. */
function vigiar(base: NotinhaApi): NotinhaApi {
  const out: Record<string, unknown> = {};
  for (const [nome, fn] of Object.entries(base) as [string, (...a: unknown[]) => Promise<unknown>][]) {
    out[nome] = SEM_VIGIA.has(nome)
      ? fn
      : async (...args: unknown[]) => {
          try {
            return await fn(...args);
          } catch (e) {
            if (e instanceof ApiError && e.status === 401 && typeof window !== "undefined") window.dispatchEvent(new Event(SESSAO_EXPIRADA));
            throw e;
          }
        };
  }
  return out as unknown as NotinhaApi;
}

export const api: NotinhaApi = vigiar(API_MODE === "http" ? httpApi : mockApi);

export * from "./types";
