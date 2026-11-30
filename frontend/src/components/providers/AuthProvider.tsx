"use client";

import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { api, gravarToken, lerToken } from "@/lib/api";

interface Usuario {
  id: string;
  nome: string;
  email: string;
}

interface AuthContextType {
  usuario: Usuario | null;
  // so guardam a sessao: quem chama mostra o sucesso e navega
  login: (dados: { email: string; senha: string }) => Promise<void>;
  cadastro: (dados: { nome: string; email: string; senha: string }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType>({} as AuthContextType);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const router = useRouter();
  const queryClient = useQueryClient();

  useEffect(() => {
    // o 401 o api.ts ja trata, guardando o ?redirect=; falha de rede nao desloga
    if (lerToken()) api<Usuario>("/auth/eu").then(setUsuario, () => setUsuario(null));
  }, []);

  // login e cadastro so mudam a rota; os dois devolvem token e usuario
  async function entrar(caminho: string, dados: object) {
    const data = await api<{ token: string; usuario: Usuario }>(caminho, { method: "POST", body: JSON.stringify(dados) });
    gravarToken(data.token);
    setUsuario(data.usuario);
  }

  function logout() {
    gravarToken("", 0);
    // o router.push nao recarrega: sem isso a proxima conta ve as sessoes desta
    queryClient.clear();
    setUsuario(null);
    router.push("/login");
  }

  return (
    <AuthContext.Provider value={{ usuario, login: (d) => entrar("/auth/login", d), cadastro: (d) => entrar("/auth/cadastro", d), logout }}>
      {children}
    </AuthContext.Provider>
  );
}

// Hook customizado para usar a autenticação de forma simples em qualquer componente
export const useAuth = () => useContext(AuthContext);