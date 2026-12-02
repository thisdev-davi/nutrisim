import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

// auditoria de acessibilidade (NS-061): axe nas regras wcag a e aa, nos dois
// temas, e nada de rolagem horizontal (o projeto celular roda em 360 px).
// soft: uma tela com problema nao esconde as seguintes
export async function auditar(page: Page, tela: string) {
  // sem isto o axe mede a cor no meio da transicao da troca de tema
  await page.addStyleTag({ content: "*, *::before, *::after { transition: none !important; animation: none !important }" });
  for (const tema of ["light", "dark"] as const) {
    // o tema padrao segue o sistema (next-themes com enableSystem)
    await page.emulateMedia({ colorScheme: tema });
    await expect(page.locator("html")).toHaveClass(tema === "dark" ? /\bdark\b/ : /^(?!.*\bdark\b)/);
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const graves = violations
      .filter((v) => v.impact === "critical" || v.impact === "serious")
      .map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
    expect.soft(graves, `${tela} (${tema}): violações graves`).toEqual([]);
  }

  const sobra = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect.soft(sobra, `${tela}: rolagem horizontal`).toBeLessThanOrEqual(0);
}
