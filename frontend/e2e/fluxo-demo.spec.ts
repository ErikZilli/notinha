import { expect, test } from "@playwright/test";

test("demo: entra sem cadastro, lê a nota de exemplo, vê resultado e gastos", async ({ page, isMobile }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/entrar$/);
  await expect(page.getByRole("note")).toContainText("Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail.");

  await page.getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  await expect(page.getByRole("heading", { name: "Tire a foto. A gente organiza." })).toBeVisible();

  // a nota de exemplo é lida com a animação; o botão só libera no fim
  const verResultado = page.getByRole("button", { name: "Ver resultado" });
  await expect(verResultado).toBeDisabled();
  await expect(page.getByRole("heading", { name: /Pronto\. 8 itens organizados\./ })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("Soma dos itens confere com o total do cupom")).toBeVisible();
  await expect(page.getByText("R$ 136,60").first()).toBeVisible();
  await verResultado.click();

  await expect(page).toHaveURL(/\/resultado$/);
  await expect(page.getByRole("heading", { name: "8 itens, 3 categorias" })).toBeVisible();
  await expect(page.getByRole("cell", { name: /Arroz branco tipo 1, 5 kg/ })).toBeVisible();
  await expect(page.getByTestId("imposto-hoje")).toHaveText("R$ 8,48");
  await expect(page.getByTestId("imposto-2027")).toHaveText("R$ 9,63");

  // trocar o regime recalcula a parte de hoje
  await page.getByRole("button", { name: "Lucro presumido 3,65%" }).click();
  await expect(page.getByRole("button", { name: "Lucro presumido 3,65%" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("imposto-hoje")).toHaveText("R$ 3,35");

  const nav = page.getByRole("navigation", { name: isMobile ? "Telas no celular" : "Telas", exact: true });
  await nav.getByRole("link", { name: /gastos/i }).click();
  await expect(page).toHaveURL(/\/gastos$/);
  await expect(page.getByRole("heading", { name: "Dezembro de 2026" })).toBeVisible();
  await expect(page.getByText("hoje, R$ 1.284,37")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Preço do mesmo produto" })).toBeVisible();
  await expect(page.getByText("Hortifruti Pé de Fruta")).toBeVisible();
});

test("demo é só leitura: enviar foto mostra aviso", async ({ page }) => {
  await page.goto("/entrar");
  await page.getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  await page.getByLabel("Foto do cupom").setInputFiles({ name: "cupom.jpg", mimeType: "image/jpeg", buffer: Buffer.from([0xff, 0xd8, 0xff]) });
  await expect(page.getByRole("alert").filter({ hasText: "só leitura" })).toBeVisible();
});

test("cadastro simples entra na conta e cada conta começa vazia", async ({ page }) => {
  await page.goto("/entrar");
  await page.getByLabel("Nome").fill("Pessoa Teste");
  await page.getByLabel("E-mail").fill(`teste-${Date.now()}@exemplo.com`);
  await page.getByLabel("Senha").fill("senha-de-teste");
  await page.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await expect(page).toHaveURL(/\/ler$/);
  await page.goto("/gastos");
  await expect(page.getByRole("heading", { name: "Seus gastos aparecem aqui" })).toBeVisible();
});
