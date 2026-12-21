import type { Page } from "@playwright/test";
import { expect, test } from "./console";

async function cadastrarELer(page: Page) {
  await page.goto("/entrar");
  const e = page.locator("main.auth");
  await e.getByLabel("Nome").fill("Pessoa Corrige");
  await e.getByLabel("E-mail").fill(`corr-${Date.now()}-${Math.random().toString(36).slice(2, 6)}@exemplo.com`);
  await e.getByLabel("Senha").fill("uma-senha-boa-9");
  await e.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await expect(page).toHaveURL(/\/ler$/);
  await lerXml(page);
}

async function lerXml(page: Page) {
  await page.goto("/ler");
  await page.locator("#arq-xml").setInputFiles({ name: "nota.xml", mimeType: "text/xml", buffer: Buffer.from("<nfeProc/>") });
  // o palco anima o cupom de exemplo enquanto espera: "Pronto." sozinho não prova que a leitura voltou
  await expect(page.getByText("nota.xml", { exact: true })).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole("heading", { name: /Pronto\./ })).toBeVisible({ timeout: 20000 });
  await page.getByRole("button", { name: "Ver resultado" }).click();
  await expect(page).toHaveURL(/\/resultado$/);
}

test("corrigir item: nome, categoria e NCM da tabela oficial, e a regra vale para a próxima nota", async ({ page }) => {
  await cadastrarELer(page);
  const tela = page.getByRole("region", { name: "Resultado da nota" });
  await tela.getByRole("button", { name: "Corrigir Biscoito recheado (130 g)" }).click();

  const dlg = page.getByRole("dialog", { name: "Corrigir item" });
  await expect(dlg).toBeVisible();
  await expect(dlg).toContainText("BISC RECHEADO CHOC 130G");
  await expect(dlg.getByRole("note")).toHaveText("Nas próximas notas este produto já vem assim.");
  await expect(dlg.getByRole("button", { name: "Salvar correção" })).toBeDisabled();

  await dlg.getByLabel("Nome").fill("Biscoito de chocolate (130 g)");
  await dlg.getByLabel("Categoria").selectOption("padaria");

  // busca na tabela oficial, escolhendo pelo teclado
  const ncm = dlg.getByRole("combobox", { name: "NCM (tabela oficial)" });
  await ncm.fill("x");
  await expect(dlg.getByText("Deixe em branco para manter o NCM atual.")).toBeVisible();
  await ncm.fill("1905");
  const lista = dlg.getByRole("listbox", { name: "NCMs encontrados" });
  await expect(lista).toBeVisible();
  await ncm.press("ArrowDown");
  await expect(lista.getByRole("option").first()).toHaveAttribute("aria-selected", "true");
  const escolhido = (await lista.getByRole("option").first().locator("b").innerText()).trim();
  await ncm.press("Enter");
  await expect(dlg.getByText(escolhido)).toBeVisible();
  await expect(dlg.getByRole("button", { name: "Trocar" })).toBeVisible();

  await dlg.getByRole("button", { name: "Salvar correção" }).click();
  await expect(dlg).toBeHidden();
  await expect(tela.getByRole("status")).toContainText("Biscoito de chocolate (130 g) corrigido. Nas próximas notas este produto já vem assim.");
  const linha = tela.getByRole("row").filter({ hasText: "Biscoito de chocolate (130 g)" });
  await expect(linha).toContainText("Padaria");

  // próxima nota com o mesmo produto já chega corrigida
  await lerXml(page);
  const linha2 = page.getByRole("region", { name: "Resultado da nota" }).getByRole("row").filter({ hasText: "Biscoito de chocolate (130 g)" });
  await expect(linha2).toContainText("Padaria");
  await expect(linha2).toContainText(escolhido);
});

test("corrigir item: Esc fecha sem salvar e a busca sem resultado avisa", async ({ page }) => {
  await cadastrarELer(page);
  const tela = page.getByRole("region", { name: "Resultado da nota" });
  await tela.getByRole("button", { name: "Corrigir Chocolate ao leite (90 g)" }).click();
  const dlg = page.getByRole("dialog", { name: "Corrigir item" });
  await dlg.getByRole("combobox", { name: "NCM (tabela oficial)" }).fill("zzzz produto inexistente");
  await expect(dlg.getByText("Nada na tabela com esse termo.")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dlg).toBeHidden();
  await expect(tela.getByRole("row").filter({ hasText: "Chocolate ao leite (90 g)" })).toContainText("Alimentos");
});

test("na demo não há botão de corrigir, e a tela explica por quê", async ({ page }) => {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page.getByRole("heading", { name: /Pronto\./ })).toBeVisible({ timeout: 20000 });
  await page.getByRole("button", { name: "Ver resultado" }).click();
  const tela = page.getByRole("region", { name: "Resultado da nota" });
  await expect(tela.getByText(/Na conta de demonstração os itens não podem ser corrigidos/)).toBeVisible();
  await expect(tela.getByRole("button", { name: /^Corrigir / })).toHaveCount(0);
});
