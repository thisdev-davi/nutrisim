import { render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import HistoricoPage from "../page";

const item = (id: string, etapa: string, nota: number | null, descobertas_pct: number | null) => ({
  id,
  etapa,
  perfil: "Diabetes tipo 2",
  dificuldade: "medio",
  criada_em: "2026-10-21T12:00:00Z",
  concluida: etapa === "feedback",
  nota,
  descobertas_pct,
});

function renderizar(historico: unknown) {
  global.fetch = jest.fn().mockResolvedValue({ ok: true, json: async () => historico });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <HistoricoPage />
    </QueryClientProvider>
  );
}

describe("HistoricoPage", () => {
  it("lista as sessoes com o link do feedback ou para continuar", async () => {
    renderizar({
      sessoes: [item("s3", "plano", null, null), item("s2", "feedback", 81.6, null), item("s1", "feedback", 64, 50)],
      evolucao: [
        { numero: 1, sessao_id: "s1", criada_em: "2026-10-20T12:00:00Z", nota: 64, descobertas_pct: 50 },
        { numero: 2, sessao_id: "s2", criada_em: "2026-10-21T12:00:00Z", nota: 81.6, descobertas_pct: null },
      ],
    });

    expect(await screen.findByRole("heading", { name: "3 sessões" })).toBeInTheDocument();
    const links = screen.getAllByRole("link", { name: /Diabetes tipo 2/ });
    expect(links.map((l) => l.getAttribute("href"))).toEqual(["/sessoes/s3", "/sessoes/s2", "/sessoes/s1"]);
    expect(links[0]).toHaveTextContent("Etapa 3 de 5 · Plano alimentar");
    expect(links[0]).toHaveTextContent("Continuar");
    // descobertas null: so a nota aparece
    expect(links[1]).toHaveTextContent("Nota 82Ver feedback");
    expect(links[2]).toHaveTextContent("Nota 64 · 50% descoberto");
  });

  it("descreve o grafico numa tabela para leitor de tela", async () => {
    renderizar({
      sessoes: [item("s1", "feedback", 64, null)],
      evolucao: [{ numero: 1, sessao_id: "s1", criada_em: "2026-10-20T12:00:00Z", nota: 64, descobertas_pct: null }],
    });

    const tabela = await screen.findByRole("table", { name: /Evolução por sessão concluída/ });
    const [, linha] = within(tabela).getAllByRole("row");
    expect(within(linha).getAllByRole("cell").map((c) => c.textContent)).toEqual(["1", "20 out", "64", "Caso sem informação oculta"]);
  });

  it("sem sessao concluida mostra o estado vazio", async () => {
    renderizar({ sessoes: [], evolucao: [] });

    expect(await screen.findByRole("heading", { name: "Nenhuma sessão concluída ainda" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Nova sessão/ })).toHaveAttribute("href", "/caso/novo");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("com sessao em andamento mostra o vazio e a lista para continuar", async () => {
    renderizar({ sessoes: [item("s1", "anamnese", null, null)], evolucao: [] });

    expect(await screen.findByRole("heading", { name: "Nenhuma sessão concluída ainda" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Diabetes tipo 2/ })).toHaveTextContent("Etapa 2 de 5 · AnamneseContinuar");
    expect(screen.queryByRole("link", { name: /Nova sessão/ })).not.toBeInTheDocument();
  });
});
