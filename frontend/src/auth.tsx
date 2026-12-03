import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, definirToken, quandoSessaoExpirar, temToken } from "./api";
import type { Usuario } from "./types";

interface Sessao {
  usuario: Usuario | null;
  carregando: boolean;
  entrar: (email: string, senha: string) => Promise<void>;
  sair: () => void;
}

const SessaoContexto = createContext<Sessao | null>(null);

export function SessaoProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregando, setCarregando] = useState(temToken());

  const sair = useCallback(() => {
    definirToken(null);
    setUsuario(null);
  }, []);

  useEffect(() => {
    quandoSessaoExpirar(() => setUsuario(null));
    if (!temToken()) return;
    api<Usuario>("/auth/me")
      .then(setUsuario)
      .catch(() => definirToken(null))
      .finally(() => setCarregando(false));
  }, []);

  const entrar = useCallback(async (email: string, senha: string) => {
    const resposta = await api<{ access_token: string; usuario: Usuario }>("/auth/login", {
      method: "POST",
      body: { email, senha },
    });
    definirToken(resposta.access_token);
    setUsuario(resposta.usuario);
  }, []);

  return <SessaoContexto.Provider value={{ usuario, carregando, entrar, sair }}>{children}</SessaoContexto.Provider>;
}

export function useSessao(): Sessao {
  const sessao = useContext(SessaoContexto);
  if (!sessao) throw new Error("useSessao precisa estar dentro de SessaoProvider");
  return sessao;
}
