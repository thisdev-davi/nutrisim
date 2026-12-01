import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { api } from "../../../../../lib/api";
import { EtapaSessao } from "../EtapaSessao";

// caminho relativo: o jest.mock com "@/" nao resolve dentro de "(app)"
jest.mock("../../../../../lib/api", () => ({ api: jest.fn() }));

const SESSAO = { id: "s1", etapa: "anamnese", perfil_id: "p", dificuldade: "medio", paciente: { nome: "João", idade: 50, queixa_principal: "pressao alta" }, mensagens: [] };

const AVALIACAO = { nota: 80, descobertas_pct: null, conduta_esperada: "plano", conduta_escolhida: "plano", criterios: [], pontos_fortes: [], lacunas: [], descobertas: [], nao_descobertas: [] };

const renderizar = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <EtapaSessao sessaoId="s1" />
    </QueryClientProvider>
  );

// o indicador aparece duas vezes (celular e desktop); vale o primeiro
const etapaAtual = () => screen.getAllByRole("listitem").find((li) => li.getAttribute("aria-current") === "step");

describe("EtapaSessao", () => {
  beforeEach(() => jest.mocked(api).mockReset());

  it("abre o retorno so com as falas do retorno", async () => {
    const mensagens = [
      { id: "1", etapa: "anamnese", autor: "estudante", texto: "Qual sua rotina?", criada_em: "2026-12-01T10:00:00Z" },
      { id: "2", etapa: "retorno", autor: "paciente", texto: "Segui pouco o plano.", criada_em: "2026-12-08T10:00:00Z" },
    ];
    jest.mocked(api).mockImplementation(async (caminho) => (caminho === "/perfis" ? {} : { ...SESSAO, etapa: "retorno", mensagens }));
    renderizar();
    expect(await screen.findByText("Segui pouco o plano.")).toBeInTheDocument();
    expect(screen.queryByText("Qual sua rotina?")).not.toBeInTheDocument();
    expect(etapaAtual()).toHaveTextContent("Retorno e feedback");
  });

  it("encerra o retorno, tenta de novo depois do 503 e abre o feedback sem buscar de novo", async () => {
    let tentativas = 0;
    jest.mocked(api).mockImplementation(async (caminho) => {
      if (caminho.endsWith("/retorno/encerrar")) {
        if (!tentativas++) throw { codigo: "avaliacao_nao_gerada", mensagem: "Não foi possível avaliar agora." };
        return AVALIACAO;
      }
      // depois de avaliada, a sessao ja vem concluida
      return caminho === "/perfis" ? {} : { ...SESSAO, etapa: tentativas > 1 ? "feedback" : "retorno" };
    });
    HTMLDialogElement.prototype.showModal = jest.fn();
    HTMLDialogElement.prototype.close = jest.fn();
    const user = userEvent.setup();
    renderizar();

    await user.click(await screen.findByRole("button", { name: "Ver o feedback" }));
    await user.click(screen.getByRole("button", { name: "Encerrar e ver o feedback", hidden: true }));
    expect(await screen.findByText("Não foi possível avaliar agora.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Tentar de novo", hidden: true }));

    expect(await screen.findByText("Feedback da consulta")).toBeInTheDocument();
    expect(screen.getByText("80")).toBeInTheDocument();
    expect(jest.mocked(api).mock.calls.some(([c]) => c.endsWith("/feedback"))).toBe(false);
  });

  it("encerra a anamnese e passa para o plano sem recarregar a sessao", async () => {
    jest.mocked(api).mockImplementation(async (caminho) => {
      if (caminho.endsWith("/plano")) throw { codigo: "plano_nao_encontrado", mensagem: "nenhum plano salvo" };
      return caminho.endsWith("/encerrar") ? { etapa: "plano" } : caminho === "/perfis" ? {} : SESSAO;
    });
    // o jsdom nao implementa o dialog
    HTMLDialogElement.prototype.showModal = jest.fn();
    HTMLDialogElement.prototype.close = jest.fn();
    const user = userEvent.setup();
    renderizar();
    await screen.findByText("João, 50 anos");
    expect(etapaAtual()).toHaveTextContent("Anamnese");

    await user.click(screen.getByRole("button", { name: "Montar o plano" }));
    await user.click(screen.getByRole("button", { name: "Encerrar e montar o plano", hidden: true }));

    expect(await screen.findByText("Monte o plano alimentar")).toBeInTheDocument();
    expect(etapaAtual()).toHaveTextContent("Plano alimentar");
    expect(jest.mocked(api).mock.calls.filter(([c]) => c === "/sessoes/s1")).toHaveLength(1);
  });
});
