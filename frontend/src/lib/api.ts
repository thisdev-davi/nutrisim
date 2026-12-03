import { env } from "@/lib/env";

export interface Erro {
  codigo: string;
  mensagem: string;
}

// gravado pelo AuthProvider no login; o proxy.ts le o mesmo cookie
export const COOKIE_TOKEN = "nutrisim_token";

export const lerToken = () => document.cookie.split("; ").find((c) => c.startsWith(`${COOKIE_TOKEN}=`))?.split("=")[1];

// o cookie dura o mesmo que o token do backend (8 h); duracao 0 apaga
export function gravarToken(token: string, segundos = 60 * 60 * 8) {
  document.cookie = `${COOKIE_TOKEN}=${token}; path=/; max-age=${segundos}; samesite=lax`;
}

// toda chamada ao backend passa aqui: manda o bearer e devolve o erro do contrato
export async function requisitar(caminho: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const t = lerToken();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  if (init.body) headers.set("Content-Type", "application/json");
  const resp = await fetch(`${env.api.url}/api${caminho}`, { ...init, headers }).catch((e) => {
    // cancelado por quem chamou: nao e erro de conexao
    if (init.signal?.aborted) throw e;
    // sem resposta (offline, ou o backend acordando no render free): o fetch rejeita sem corpo
    throw { codigo: "sem_conexao", mensagem: "Não foi possível conectar ao servidor. Ele pode estar iniciando: aguarde alguns segundos e tente de novo." } as Erro;
  });
  if (resp.ok) return resp;
  if (resp.status === 401) {
    // token vencido: limpa e manda pro login, voltando para onde estava
    gravarToken("", 0);
    if (!location.pathname.startsWith("/login")) location.href = `/login?redirect=${encodeURIComponent(location.pathname)}`;
  }
  const corpo = await resp.json().catch(() => null);
  throw (corpo?.erro ?? { codigo: `http_${resp.status}`, mensagem: "Algo deu errado. Tente de novo." }) as Erro;
}

export async function api<T>(caminho: string, init?: RequestInit): Promise<T> {
  return (await requisitar(caminho, init)).json();
}
