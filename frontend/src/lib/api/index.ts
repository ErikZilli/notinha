import { EXEMPLO_ID } from "./fixtures";
import { httpApi } from "./http";
import { mockApi } from "./mock";
import type { NotinhaApi } from "./types";

/**
 * NEXT_PUBLIC_API_MODE:
 * - `mock` (padrão): tudo no navegador, com os dados fictícios do mockup.
 * - `misto`: leitura de nota (foto, XML, QR, recálculo por regime) no backend real;
 *   login, nota de exemplo, lista e gastos ainda no mock (endpoints que o backend não tem).
 * - `http`: tudo no backend.
 */
const modo = process.env.NEXT_PUBLIC_API_MODE;
export const API_MODE: "mock" | "misto" | "http" = modo === "http" || modo === "misto" ? modo : "mock";

const mistoApi: NotinhaApi = {
  ...mockApi,
  lerFoto: httpApi.lerFoto,
  lerXml: httpApi.lerXml,
  lerQr: httpApi.lerQr,
  obterNota: (token, id, regime) =>
    id === EXEMPLO_ID ? mockApi.obterNota(token, id, regime) : httpApi.obterNota(token, id, regime),
};

export const api: NotinhaApi = API_MODE === "http" ? httpApi : API_MODE === "misto" ? mistoApi : mockApi;

export * from "./types";
