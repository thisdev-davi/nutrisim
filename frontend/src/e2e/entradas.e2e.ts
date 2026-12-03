import { expect, test } from "@playwright/test";
import { adicionarAlimento, cadastrar, criarSessao, encerrarAnamnese } from "./apoio";

// validacao das entradas no navegador (NS-061): o que o front recusa antes da api

test.describe("cadastro", () => {
  test.beforeEach(({ page }) => page.goto("/cadastro"));

  for (const [senha, mensagem] of [
    ["abc12", "Use pelo menos 8 caracteres. Faltam 3."],
    ["segredo#", "Inclua pelo menos um número."],
    ["segredo12", "Inclua pelo menos um caractere especial, como ! ou #."],
    ["segredo 12", "Inclua pelo menos um caractere especial, como ! ou #."],
  ]) {
    test(`senha "${senha}" é recusada`, async ({ page }) => {
      await page.getByLabel("Senha", { exact: true }).fill(senha);
      await page.getByRole("button", { name: "Criar conta e entrar" }).click();
      await expect(page.getByText(mensagem)).toBeVisible();
      await expect(page).toHaveURL(/cadastro/);
    });
  }

  test("a senha fica mascarada até pedir para mostrar", async ({ page }) => {
    const senha = page.getByLabel("Senha", { exact: true });
    await senha.fill("consulta#1");
    await expect(senha).toHaveAttribute("type", "password");
    await page.getByRole("button", { name: "Mostrar senha" }).click();
    await expect(senha).toHaveAttribute("type", "text");
    await page.getByRole("button", { name: "Ocultar senha" }).click();
    await expect(senha).toHaveAttribute("type", "password");
  });

  for (const email of ["ana", "ana@", "ana@exemplo", "ana exemplo@x.com"]) {
    test(`e-mail "${email}" é recusado`, async ({ page }) => {
      await page.getByLabel("E-mail").fill(email);
      await page.getByLabel("E-mail").blur();
      await expect(page.getByText("Informe um e-mail válido, como voce@exemplo.com.")).toBeVisible();
    });
  }

  test("nome só com espaços é recusado", async ({ page }) => {
    await page.getByLabel("Nome").fill("   ");
    await page.getByLabel("Nome").blur();
    await expect(page.getByText("Informe seu nome.")).toBeVisible();
  });
});

test("gramas só aceita número entre 1 e 2000", async ({ page }) => {
  await cadastrar(page);
  await criarSessao(page);
  await encerrarAnamnese(page);
  await adicionarAlimento(page, "Almoço", "arroz");
  const gramas = page.getByRole("spinbutton").or(page.getByRole("textbox", { name: /^Gramas de/ })).first();
  const encerrar = page.getByRole("button", { name: "Encerrar o plano e ver cenários" });
  await expect(encerrar).toBeEnabled();

  // o que se digita -> o que o campo guarda
  for (const [digitado, guardado] of [["abc", ""], ["-50", "50"], ["1e3", "13"], ["12a5", "125"]]) {
    await gramas.fill("");
    await gramas.pressSequentially(digitado);
    expect.soft(await gramas.inputValue(), `digitou ${digitado}`).toBe(guardado);
  }
  for (const fora of ["0", "2001"]) {
    await gramas.fill(fora);
    await expect(page.getByText("Porção entre 1 e 2.000 g para salvar")).toBeVisible();
    await expect(gramas).toHaveAttribute("aria-invalid", "true");
    await expect(encerrar).toBeDisabled();
  }
  await gramas.fill("2000");
  await expect(page.getByText("Salvo", { exact: true })).toBeVisible();
  await expect(encerrar).toBeEnabled();
});

test("a pergunta e o motivo param em 2000 caracteres", async ({ page }) => {
  await cadastrar(page);
  await criarSessao(page);
  const longo = "a".repeat(2100);
  const pergunta = page.getByLabel("Pergunta para o paciente");
  await expect(page.getByRole("button", { name: "Enviar pergunta" })).toBeDisabled();
  await pergunta.fill("   ");
  await expect(page.getByRole("button", { name: "Enviar pergunta" })).toBeDisabled();
  await pergunta.fill("");
  await pergunta.focus();
  await page.evaluate((t) => document.execCommand("insertText", false, t), longo);
  expect((await pergunta.inputValue()).length).toBe(2000);
  await pergunta.fill("");

  await encerrarAnamnese(page);
  await page.getByRole("button", { name: "Encaminhar o paciente" }).click();
  const motivo = page.getByLabel("Motivo do encaminhamento");
  await expect(page.getByRole("button", { name: "Encaminhar", exact: true })).toBeDisabled();
  await motivo.focus();
  await page.evaluate((t) => document.execCommand("insertText", false, t), longo);
  await expect(page.getByText("2000/2000")).toBeVisible();
});
