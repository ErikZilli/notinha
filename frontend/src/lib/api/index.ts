import { httpApi } from "./http";
import { mockApi } from "./mock";
import type { NotinhaApi } from "./types";

/**
 * NEXT_PUBLIC_API_MODE:
 * - `mock` (padrão): tudo no navegador, com os dados fictícios do mockup.
 * - `http`: backend real em NEXT_PUBLIC_API_URL (padrão http://localhost:8000).
 */
export const API_MODE: "mock" | "http" = process.env.NEXT_PUBLIC_API_MODE === "http" ? "http" : "mock";

export const api: NotinhaApi = API_MODE === "http" ? httpApi : mockApi;

export * from "./types";
