import { expect, test, type Page } from "@playwright/test";

// fluxo principal com o llm falso: cadastro -> caso -> anamnese -> plano -> cenarios -> retorno -> feedback
async function perguntar(page: Page, texto: string) {
  const campo = page.getByPlaceholder("Escreva sua pergunta…");
  await campo.fill(texto);
  // enter, nao o botao: no next dev os botoes flutuantes do devtools cobrem ele no celular
  await campo.press("Enter");
  await expect(page.getByText("Pode perguntar o que precisar.").last()).toBeVisible();
}

async function encerrar(page: Page, botao: string | RegExp) {
  await page.getByRole("button", { name: botao }).first().click();
  await page.getByRole("dialog").getByRole("button", { name: botao }).click();
}

test("percorre a consulta inteira", async ({ page }) => {
  await page.goto("/cadastro");
  await page.getByLabel("Nome").fill("Estudante E2E");
  await page.getByLabel("E-mail").fill(`e2e-${Date.now()}-${Math.random().toString(36).slice(2)}@exemplo.com`);
  await page.getByLabel("Senha", { exact: true }).fill("Senha@forte123");
  await page.getByRole("button", { name: "Criar conta e entrar" }).click();
  await page.waitForURL((url) => url.pathname === "/");

  await page.goto("/caso/novo");
  await page.getByLabel("Patologia ou objetivo").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Gerar paciente e iniciar" }).click();
  await page.waitForURL(/\/sessoes\//);

  await perguntar(page, "O que você costuma comer no café da manhã?");
  await encerrar(page, /montar o plano/i);

  await page.getByPlaceholder("Buscar alimento na TACO…").first().fill("arroz");
  await page.getByRole("option").first().click();
  await expect(page.getByText("Salvo", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Encerrar o plano e ver cenários" }).click();

  await expect(page.getByRole("heading", { name: "Cenários do plano" })).toBeVisible();
  await page.getByRole("button", { name: "Ir para o retorno" }).click();

  await perguntar(page, "Como foram as últimas semanas com o plano?");
  await encerrar(page, /ver o feedback/i);

  await expect(page.getByRole("heading", { name: "Feedback da consulta" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Nota por critério" })).toBeVisible();
});
