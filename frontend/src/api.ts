/** Cliente HTTP da API. O token JWT fica só nesta aba (sessionStorage). */

const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const CHAVE_TOKEN = "airconex_token";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

function lerToken(): string | null {
  try {
    return sessionStorage.getItem(CHAVE_TOKEN);
  } catch {
    return null;
  }
}

let token: string | null = lerToken();
let aoExpirarSessao: (() => void) | null = null;

export function definirToken(novo: string | null): void {
  token = novo;
  try {
    if (novo) sessionStorage.setItem(CHAVE_TOKEN, novo);
    else sessionStorage.removeItem(CHAVE_TOKEN);
  } catch {
    /* armazenamento indisponível: o token fica só em memória */
  }
}

export function temToken(): boolean {
  return token !== null;
}

export function quandoSessaoExpirar(fn: () => void): void {
  aoExpirarSessao = fn;
}

type Detalhe = string | { campo: string; mensagem: string }[] | undefined;

function mensagemDeErro(detalhe: Detalhe, status: number): string {
  if (typeof detalhe === "string") return detalhe;
  if (Array.isArray(detalhe) && detalhe.length > 0) {
    return detalhe.map((e) => (e.campo ? `${e.campo}: ${e.mensagem}` : e.mensagem)).join(" · ");
  }
  if (status === 0) return "Não foi possível conectar ao servidor.";
  return "Algo deu errado. Tente novamente.";
}

export async function api<T>(caminho: string, opcoes: { method?: string; body?: unknown } = {}): Promise<T> {
  let resposta: Response;
  try {
    resposta = await fetch(BASE_URL + caminho, {
      method: opcoes.method ?? "GET",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: opcoes.body === undefined ? undefined : JSON.stringify(opcoes.body),
    });
  } catch {
    throw new ApiError(0, mensagemDeErro(undefined, 0));
  }

  if (resposta.status === 204) return undefined as T;
  const dados = await resposta.json().catch(() => null);
  if (!resposta.ok) {
    if (resposta.status === 401 && caminho !== "/auth/login") {
      definirToken(null);
      aoExpirarSessao?.();
    }
    throw new ApiError(resposta.status, mensagemDeErro(dados?.detail, resposta.status));
  }
  return dados as T;
}
