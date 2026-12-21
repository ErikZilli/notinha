import { CHAVE_SP } from "../src/lib/api/fixtures";
import { mascarar } from "../src/lib/chave";
import { expect, test } from "./console";

test.beforeEach(async ({ page }) => {
  await page.goto("/entrar");
  await page.getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
});

test("chave com DV errado não deixa consultar", async ({ page }) => {
  await page.getByRole("button", { name: /Chave de 44 dígitos/ }).click();
  const campo = page.getByLabel("Chave de acesso de 44 dígitos");
  await campo.fill("4326 1200");
  await expect(page.getByText("8 de 44 dígitos")).toBeVisible();
  const errada = CHAVE_SP.slice(0, 43) + ((Number(CHAVE_SP[43]) + 1) % 10);
  await campo.fill(errada);
  await expect(campo).toHaveValue(mascarar(errada));
  await expect(page.getByText("Dígito verificador não confere")).toBeVisible();
  await expect(page.getByRole("button", { name: "Consultar chave" })).toBeDisabled();
});

test("NF-e de outro estado: mostra o que a chave revela e convida a mandar foto ou XML", async ({ page }) => {
  await page.getByRole("button", { name: /Chave de 44 dígitos/ }).click();
  await page.getByRole("button", { name: "NF-e de SP (fictícia)" }).click();
  await expect(page.getByText("Dígito verificador confere")).toBeVisible();
  await page.getByRole("button", { name: "Consultar chave" }).click();
  const painel = page.getByRole("region", { name: "O que a chave revela" });
  await expect(painel.getByRole("heading")).toContainText("NF-e de São Paulo, novembro de 2026");
  await expect(painel).toContainText("22.222.222/0001-22 · Distribuidora Modelo Fictícia S.A.");
  await expect(painel).toContainText("Só a chave");
  await expect(painel.getByText("Enviar foto do cupom")).toBeVisible();
});

test("NFC-e do RS: painel da chave e a nota completa", async ({ page }) => {
  await page.getByRole("button", { name: /Chave de 44 dígitos/ }).click();
  await page.getByRole("button", { name: "NFC-e do RS (fictícia)" }).click();
  await page.getByRole("button", { name: "Consultar chave" }).click();
  const painel = page.getByRole("region", { name: "O que a chave revela" });
  await expect(painel).toContainText("Nota completa no SVRS");
  await expect(painel.getByRole("heading")).toContainText("NFC-e do Rio Grande do Sul");
  await expect(page.getByRole("heading", { name: /Pronto\. 8 itens organizados\./ })).toBeVisible({ timeout: 15_000 });
});
