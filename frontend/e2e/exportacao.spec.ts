import type { Page } from "@playwright/test";
import { expect, test } from "./console";

async function abrirForno(page: Page) {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  const galeria = page.getByRole("region", { name: /Teste com uma de verdade/ });
  await galeria.getByRole("listitem").filter({ hasText: "Exportação de fornos industriais" }).getByRole("button", { name: /Ler o exemplo/ }).click();
  await expect(page).toHaveURL(/\/resultado$/);
  return page.getByRole("region", { name: "Resultado da nota" });
}

/** Cada valor em destaque ocupa uma linha só e cabe na caixa. */
async function semQuebra(page: Page) {
  const caixas = page.getByRole("region", { name: "Resultado da nota" }).locator(".valor-fluido");
  await expect(caixas).toHaveCount(3);
  for (const v of await caixas.all()) {
    const m = await v.evaluate((el) => {
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      const pai = el.parentElement!.getBoundingClientRect();
      return { texto: el.textContent, altura: r.height, fonte: parseFloat(cs.fontSize), cabe: el.scrollWidth <= Math.ceil(r.width) + 1 && r.right <= pai.right + 1 };
    });
    expect(m.altura, `${m.texto} em uma linha`).toBeLessThan(m.fonte * 1.6);
    expect(m.cabe, `${m.texto} cabe na caixa`).toBe(true);
    expect(m.fonte, `${m.texto} legível`).toBeGreaterThanOrEqual(14);
  }
}

test("exportação: selo do motivo, exemplo público e sem imposto nos dois casos", async ({ page }) => {
  const tela = await abrirForno(page);
  await expect(tela.getByRole("heading", { name: /FORNOS LTDA/ })).toContainText("exemplo público");
  await expect(tela.getByText("loja fictícia")).toHaveCount(0);

  // o selo vem do motivo do backend: exportação, nunca cesta básica
  const tabela = tela.getByRole("table");
  await expect(tabela.locator(".chip", { hasText: "exportação, imune" })).not.toHaveCount(0);
  await expect(tabela).not.toContainText("cesta básica");

  await expect(tela.getByTestId("imposto-hoje")).toHaveText("R$ 0,00");
  await expect(tela.getByTestId("imposto-2027")).toHaveText("R$ 0,00");
  const diff = tela.locator(".diff");
  await expect(diff).toContainText("Sem imposto federal nos dois casos. Exportação: imune a PIS/Cofins hoje e a CBS/IBS em 2027.");
  await expect(diff).not.toContainText("%");
  await expect(tela.locator(".prem")).toContainText("Venda para o exterior: imune a CBS e IBS.");
  await semQuebra(page);

  // o frete está no total, mas em nenhum item: aparece como linha própria em Por categoria
  await expect(tela.getByRole("heading", { name: /FORNOS LTDA/ }).locator("..")).toContainText("NF-e 29248");
  const cat = tela.locator(".split-l");
  await expect(cat.locator("div").filter({ hasText: "Outros" }).first()).toContainText("88%");
  await expect(cat.locator(".fora")).toContainText("Frete e outros12%R$ 7.597,02");
  await expect(tela.getByRole("group", { name: "Regime da loja" })).toHaveCount(0);
  await expect(tela.locator(".tx").first()).toContainText("PIS/Cofins da própria nota");
  await expect(tela.locator(".fora-exp")).toHaveText("O total inclui frete de R$ 7.597,02, que não está nos itens.");
});

test("valores grandes (6 dígitos ou mais) não quebram linha", async ({ page }) => {
  await abrirForno(page);
  await page.evaluate(() => {
    const k = "notinha.notaAtual";
    const r = JSON.parse(sessionStorage.getItem(k)!);
    r.nota.total = "1234567.89";
    r.impostos.total_hoje = "98765.43";
    r.impostos.total_2027 = "123456.78";
    r.impostos.diferenca = "24691.35";
    sessionStorage.setItem(k, JSON.stringify(r));
  });
  await page.reload();
  const tela = page.getByRole("region", { name: "Resultado da nota" });
  await expect(tela.getByTestId("imposto-2027")).toHaveText("R$ 123.456,78");
  await expect(tela.locator(".r-total .valor-fluido")).toHaveText("R$ 1.234.567,89", { timeout: 5000 });
  await expect(tela.locator(".diff")).toContainText("(+25%)");
  await semQuebra(page);
});

test("cesta básica continua com o selo certo no cupom de exemplo", async ({ page }) => {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page.getByRole("heading", { name: /Pronto\./ })).toBeVisible({ timeout: 20000 });
  await page.getByRole("button", { name: "Ver resultado" }).click();
  const tela = page.getByRole("region", { name: "Resultado da nota" });
  await expect(tela.getByRole("heading", { name: /Mercado Girassol/ })).toContainText("loja fictícia");
  await expect(tela.getByRole("row").filter({ hasText: "Arroz branco" })).toContainText("cesta básica");
  await expect(tela.getByRole("row").filter({ hasText: "Refrigerante" })).toContainText("Imposto Seletivo");
});
