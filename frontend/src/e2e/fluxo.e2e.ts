import { expect, test } from "@playwright/test";
import { adicionarAlimento, cadastrar, encerrar, encerrarAnamnese, perguntar } from "./apoio";
import { auditar } from "./auditar";

// fluxo principal com o llm falso: cadastro -> caso -> anamnese -> plano -> cenarios -> retorno -> feedback.
// cada tela passa pela auditoria de acessibilidade (NS-061)
test("percorre a consulta inteira", async ({ page }) => {
  await page.goto("/login");
  await auditar(page, "login");
  await page.goto("/cadastro");
  await auditar(page, "cadastro");
  await cadastrar(page);
  await expect(page.getByRole("link", { name: "Nova sessão" }).first()).toBeVisible();
  await auditar(page, "início");

  await page.goto("/caso/novo");
  await expect(page.getByLabel("Patologia ou objetivo")).toBeEnabled();
  await auditar(page, "novo caso");
  await page.getByLabel("Patologia ou objetivo").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Gerar paciente e iniciar" }).click();
  await page.waitForURL(/\/sessoes\//);
  await expect(page.getByLabel("Pergunta para o paciente")).toBeVisible();
  await auditar(page, "anamnese");
  await encerrarAnamnese(page);

  await adicionarAlimento(page, "Almoço", "arroz");
  await auditar(page, "plano");
  await page.getByRole("button", { name: "Encerrar o plano e ver cenários" }).click();

  await expect(page.getByRole("heading", { name: "Cenários do plano" })).toBeVisible();
  await auditar(page, "cenários");
  await page.getByRole("button", { name: "Ir para o retorno" }).click();

  await perguntar(page, "Como foram as últimas semanas com o plano?");
  await auditar(page, "retorno");
  await encerrar(page, /ver o feedback/i);

  await expect(page.getByRole("heading", { name: "Feedback da consulta" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Nota por critério" })).toBeVisible();
  await auditar(page, "feedback");

  // concluida, a sessao sai do "continuar" e vira "ver feedback" nas recentes
  await page.goto("/");
  await expect(page.getByRole("link", { name: /Ver feedback/ })).toHaveCount(1);
  await auditar(page, "início com sessão concluída");

  await page.goto("/historico");
  await expect(page.getByRole("heading").first()).toBeVisible();
  await auditar(page, "histórico");

  await page.goto("/nao-existe");
  await auditar(page, "404");
});
