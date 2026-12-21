import { test as testPuro, type Page } from "@playwright/test";
import { expect, test } from "./console";

const tela = (page: Page) => page.getByRole("region", { name: "Minhas notas" });

async function irParaNotas(page: Page, isMobile: boolean) {
  const nav = page.getByRole("navigation", { name: isMobile ? "Telas no celular" : "Telas", exact: true });
  await nav.getByRole("link", { name: isMobile ? "Notas" : "Minhas notas" }).click();
  await expect(page).toHaveURL(/\/notas$/);
}

test("minhas notas: lista, busca, abre e exclui", async ({ page, isMobile }) => {
  await page.goto("/entrar");
  const e = page.locator("main.auth");
  await e.getByLabel("Nome").fill("Pessoa Notas");
  await e.getByLabel("E-mail").fill(`notas-${Date.now()}-${Math.random().toString(36).slice(2, 6)}@exemplo.com`);
  await e.getByLabel("Senha").fill("uma-senha-boa-9");
  await e.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await expect(page).toHaveURL(/\/ler$/);

  await irParaNotas(page, isMobile);
  await expect(tela(page).getByText("Você ainda não leu nenhuma nota")).toBeVisible();

  // lê uma nota (no mock, qualquer XML vira o cupom de exemplo)
  await page.goto("/ler");
  await page.locator("#arq-xml").setInputFiles({ name: "nota.xml", mimeType: "text/xml", buffer: Buffer.from("<nfeProc/>") });
  await expect(page.getByRole("heading", { name: /Pronto\./ })).toBeVisible({ timeout: 20000 });

  await irParaNotas(page, isMobile);
  const t = tela(page);
  await expect(t.getByRole("heading", { name: "1 nota" })).toBeVisible();
  await t.getByLabel("Buscar por loja ou produto").fill("arroz");
  await expect(t.getByRole("heading", { name: '1 nota com "arroz"' })).toBeVisible();
  await t.getByLabel("Buscar por loja ou produto").fill("picanha wagyu");
  await expect(t.getByText('Nada encontrado para "picanha wagyu"')).toBeVisible();
  await t.getByLabel("Buscar por loja ou produto").fill("");
  await expect(t.getByRole("heading", { name: "1 nota" })).toBeVisible();

  await t.getByRole("button", { name: /^Abrir a nota de / }).click();
  await expect(page).toHaveURL(/\/resultado$/);
  await expect(page.getByRole("cell", { name: /Arroz branco tipo 1 \(5 kg\)/ }).first()).toBeVisible();

  await irParaNotas(page, isMobile);
  await t.getByRole("button", { name: /^Excluir a nota de / }).click();
  await t.getByRole("button", { name: "Cancelar" }).click();
  await t.getByRole("button", { name: /^Excluir a nota de / }).click();
  await t.getByRole("button", { name: "Excluir", exact: true }).click();
  await expect(t.getByRole("status")).toHaveText("Nota excluída.");
  await expect(t.getByRole("heading", { name: /^\d+ notas?$/ })).toHaveCount(0);
});

test("minhas notas na demo: só leitura, sem excluir", async ({ page, isMobile }) => {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  await irParaNotas(page, isMobile);
  await expect(tela(page).getByText("conta demo: só leitura")).toBeVisible();
  await expect(tela(page).getByRole("button", { name: /^Abrir a nota de / }).first()).toBeVisible();
  await expect(tela(page).getByRole("button", { name: /^Excluir a nota/ })).toHaveCount(0);
});

// sem o vigia de console: o navegador registra o próprio 404 como erro
testPuro("página que não existe mostra a 404 do Notinha", async ({ page }) => {
  const r = await page.goto("/nao-existe");
  expect(r?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Essa página não existe" })).toBeVisible();
  await page.getByRole("link", { name: "Voltar para o Notinha" }).click();
  await expect(page).toHaveURL(/\/(ler|entrar)$/);
});
