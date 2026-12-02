import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { api } from "../../../../../../lib/api";
import { FeedbackTela, type Avaliacao } from "../FeedbackTela";

// caminho relativo: o jest.mock com "@/" nao resolve dentro de "(app)"
jest.mock("../../../../../../lib/api", () => ({ api: jest.fn() }));

const AVALIACAO: Avaliacao = {
  nota: 72.5,
  descobertas_pct: 50,
  conduta_esperada: "encaminhamento",
  conduta_escolhida: "plano",
  criterios: [{ criterio: 1, nome: "Acolhimento e comunicação", peso: 10, nivel: "adequado", pontos: 6.7, justificativa: "Usou perguntas abertas." }],
  pontos_fortes: ["Escutou antes de orientar"],
  lacunas: ["Não perguntou sobre o fim de semana"],
  descobertas: [{ informacao: "Trabalha à noite", trecho: "trabalho de madrugada" }],
  nao_descobertas: [{ informacao: "Bebe refrigerante todo dia", trecho: null }],
};

const SESSAO = {
  id: "s1", etapa: "feedback", perfil_id: "p", dificuldade: "medio", paciente: { nome: "João", idade: 50, queixa_principal: "pressao alta" },
  mensagens: [
    { id: "1", etapa: "anamnese", autor: "estudante", texto: "Qual sua rotina?", criada_em: "2026-12-01T10:00:00Z" },
    { id: "2", etapa: "retorno", autor: "paciente", texto: "Segui pouco o plano.", criada_em: "2026-12-08T10:00:00Z" },
  ],
};

describe("FeedbackTela", () => {
  it("reabre o feedback com a nota por criterio, as listas e a conversa completa", async () => {
    jest.mocked(api).mockImplementation(async (caminho) => (caminho.endsWith("/feedback") ? AVALIACAO : SESSAO));
    render(
      <QueryClientProvider client={new QueryClient()}>
        <FeedbackTela sessaoId="s1" />
      </QueryClientProvider>
    );

    expect(await screen.findByText("72,5")).toBeInTheDocument();
    expect(jest.mocked(api)).toHaveBeenCalledWith("/sessoes/s1/feedback");
    expect(screen.getByText("Gerado por IA")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText("Encaminhar o paciente")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Acolhimento e comunicação 6,7 de 10" })).toBeInTheDocument();
    expect(screen.getByText("Nível adequado")).toBeInTheDocument();
    expect(screen.getByText("Escutou antes de orientar")).toBeInTheDocument();
    expect(screen.getByText("Não perguntou sobre o fim de semana")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Não descobertas (1)" })).toBeInTheDocument();
    expect(screen.getByText("Bebe refrigerante todo dia")).toBeInTheDocument();

    // a conversa completa traz a anamnese e o retorno
    const conversa = screen.getByRole("heading", { name: "Conversa completa" }).closest("section")!;
    expect(await within(conversa).findByText("Qual sua rotina?")).toBeInTheDocument();
    expect(within(conversa).getByText("Segui pouco o plano.")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Nesta página" })).toBeInTheDocument();
  });

  it("mostra o erro e busca de novo no tentar de novo", async () => {
    jest.mocked(api).mockImplementation(async (caminho) => {
      if (caminho.endsWith("/feedback")) throw { codigo: "http_500", mensagem: "Algo deu errado. Tente de novo." };
      return SESSAO;
    });
    render(
      <QueryClientProvider client={new QueryClient()}>
        <FeedbackTela sessaoId="s1" />
      </QueryClientProvider>
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("Algo deu errado");
    expect(screen.getByRole("button", { name: "Tentar de novo" })).toBeInTheDocument();
  });
});
