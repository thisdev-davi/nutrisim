import { expect, type Page } from "@playwright/test";

// passos comuns dos testes e2e; cada teste cria a propria conta
export async function cadastrar(page: Page) {
  await page.goto("/cadastro");
  await page.getByLabel("Nome").fill("Estudante E2E");
  await page.getByLabel("E-mail").fill(`e2e-${crypto.randomUUID()}@exemplo.com`);
  await page.getByLabel("Senha", { exact: true }).fill("Senha@forte123");
  await page.getByRole("button", { name: "Criar conta e entrar" }).click();
  await page.waitForURL((url) => url.pathname === "/");
}

export async function criarSessao(page: Page) {
  await page.goto("/caso/novo");
  await page.getByLabel("Patologia ou objetivo").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Gerar paciente e iniciar" }).click();
  await page.waitForURL(/\/sessoes\//);
}

export async function perguntar(page: Page, texto: string) {
  const campo = page.getByLabel("Pergunta para o paciente");
  await campo.fill(texto);
  // enter, nao o botao: no next dev os botoes flutuantes do devtools cobrem ele no celular
  await campo.press("Enter");
  await expect(page.getByText("Pode perguntar o que precisar.").last()).toBeVisible();
}

export async function encerrar(page: Page, botao: string | RegExp) {
  await page.getByRole("button", { name: botao }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: botao }).click();
}

export async function encerrarAnamnese(page: Page) {
  await perguntar(page, "O que você costuma comer no café da manhã?");
  await encerrar(page, /montar o plano/i);
  await expect(page.getByRole("heading", { name: "Monte o plano alimentar" })).toBeVisible();
}

export async function adicionarAlimento(page: Page, refeicao: string, busca: string) {
  await page.getByLabel(`Adicionar alimento em ${refeicao}`, { exact: true }).fill(busca);
  await page.getByRole("option").first().click();
  await expect(page.getByText("Salvo", { exact: true })).toBeVisible();
}
