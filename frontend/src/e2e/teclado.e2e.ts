import { expect, test, type Page } from "@playwright/test";

// so teclado (NS-061): cada tab cai num elemento com foco visivel
async function tab(page: Page, ate?: string) {
  for (let i = 0; i < 40; i++) {
    await page.keyboard.press("Tab");
    // visivel = o elemento ou um ancestral proximo muda de contorno com o foco
    // (rádios e o campo de pergunta pintam o anel no pai, via has-focus-visible)
    const foco = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement;
      if (el === document.body) return null; // o tab saiu para a barra do navegador
      const cadeia = [el, el.parentElement, el.parentElement?.parentElement, el.parentElement?.parentElement?.parentElement];
      const estilo = () =>
        cadeia.map((n) => {
          const c = n && getComputedStyle(n);
          return c ? `${c.outlineStyle} ${c.outlineWidth} ${c.outlineColor} ${c.boxShadow} ${c.borderColor}` : "";
        }).join("|");
      const com = estilo();
      el.blur();
      const sem = estilo();
      el.focus();
      return { alvo: el.id || el.getAttribute("aria-label") || el.textContent?.trim().slice(0, 40), visivel: com !== sem };
    });
    if (!foco) continue;
    expect(foco.visivel, `foco sem contorno em "${foco.alvo}"`).toBe(true);
    if (!ate || foco.alvo === ate) return;
  }
  throw new Error(`tab nao chegou em "${ate}"`);
}

test("cria a conta e inicia um caso so com o teclado", async ({ page }) => {
  await page.goto("/cadastro");
  await tab(page, "nome");
  await page.keyboard.type("Estudante Teclado");
  await tab(page, "email");
  await page.keyboard.type(`tecla-${Date.now()}-${Math.random().toString(36).slice(2)}@exemplo.com`);
  await tab(page, "senha");
  await page.keyboard.type("Senha@forte123");
  await page.keyboard.press("Enter");
  await page.waitForURL((url) => url.pathname === "/");

  await page.goto("/caso/novo");
  await expect(page.getByLabel("Patologia ou objetivo")).toBeEnabled();
  await tab(page, "perfil");
  await page.keyboard.press("ArrowDown"); // primeiro perfil da lista
  await tab(page); // dificuldade
  await tab(page, "Gerar paciente e iniciar");
  await page.keyboard.press("Enter");
  await page.waitForURL(/\/sessoes\//);

  await expect(page.getByPlaceholder("Escreva sua pergunta…")).toBeVisible();
  await tab(page, "pergunta");
  await page.keyboard.type("Qual o motivo da consulta?");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Pode perguntar o que precisar.").last()).toBeVisible();
});
