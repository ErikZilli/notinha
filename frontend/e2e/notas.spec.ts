import { test as testPuro, type Page } from "@playwright/test";
import { expect, test } from "./console";

const tela = (page: Page) => page.getByRole("region", { name: "Minhas notas" });

async function irParaNotas(page: Page, isMobile: boolean) {
  const nav = page.getByRole("navigation", { name: isMobile ? "Telas no celular" : "Telas", exact: true });
  await nav.getByRole("link", { name: isMobile ? "Notas" : "Minhas notas" }).click();
  await expect(page).toHaveURL(/\/notas$/);
}

async function cadastrar(page: Page) {
  await page.goto("/entrar");
  const e = page.locator("main.auth");
  await e.getByLabel("Nome").fill("Pessoa Notas");
  await e.getByLabel("E-mail").fill(`notas-${Date.now()}-${Math.random().toString(36).slice(2, 6)}@exemplo.com`);
  await e.getByLabel("Senha").fill("uma-senha-boa-9");
  await e.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await expect(page).toHaveURL(/\/ler$/);
}

async function lerUmaNota(page: Page) {
  await page.goto("/ler");
  await page.locator("#arq-xml").setInputFiles({ name: "nota.xml", mimeType: "text/xml", buffer: Buffer.from("<nfeProc/>") });
  // o palco anima o cupom de exemplo enquanto espera: "Pronto." sozinho não prova que a leitura voltou
  await expect(page.getByText("nota.xml", { exact: true })).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole("heading", { name: /Pronto\./ })).toBeVisible({ timeout: 20000 });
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
  // o palco anima o cupom de exemplo enquanto espera: "Pronto." sozinho não prova que a leitura voltou
  await expect(page.getByText("nota.xml", { exact: true })).toBeVisible({ timeout: 20000 });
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

  // excluir: some na hora, com Desfazer por alguns segundos
  await irParaNotas(page, isMobile);
  await t.getByRole("button", { name: /^Excluir a nota de / }).click();
  const toast = page.getByRole("status").filter({ hasText: "excluída" });
  await expect(toast).toBeVisible();
  await expect(t.getByText("Você ainda não leu nenhuma nota")).toBeVisible();
  await toast.getByRole("button", { name: "Desfazer" }).click();
  await expect(t.getByRole("heading", { name: "1 nota" })).toBeVisible();
  await expect(t.getByRole("status")).toContainText("mantida");

  await t.getByRole("button", { name: /^Excluir a nota de / }).click();
  await expect(toast).toBeVisible();
  // passado o prazo, a exclusão vai para o servidor: recarregar mostra a lista vazia
  await expect(toast).toBeHidden({ timeout: 10_000 });
  await page.reload();
  await expect(tela(page).getByText("Você ainda não leu nenhuma nota")).toBeVisible();
});

test("excluir e recarregar antes do prazo: a exclusão não se perde", async ({ page, isMobile }) => {
  await cadastrar(page);
  await lerUmaNota(page);
  await irParaNotas(page, isMobile);
  const t = tela(page);
  await expect(t.getByRole("heading", { name: "1 nota" })).toBeVisible();
  await t.getByRole("button", { name: /^Excluir a nota de / }).click();
  await expect(page.getByRole("status").filter({ hasText: "excluída" })).toBeVisible();
  await page.reload();
  await expect(tela(page).getByText("Você ainda não leu nenhuma nota")).toBeVisible();
});

test("demo: período e paginação na lista de notas", async ({ page, isMobile }) => {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  await irParaNotas(page, isMobile);
  const t = tela(page);
  await expect(t.getByRole("heading", { name: "27 notas" })).toBeVisible();
  await expect(t.getByRole("button", { name: /^Abrir a nota de / })).toHaveCount(10);
  await expect(t.getByText("Mostrando 10 de 27")).toBeVisible();
  await t.getByRole("button", { name: "Carregar mais" }).click();
  await expect(t.getByRole("button", { name: /^Abrir a nota de / })).toHaveCount(20);
  await t.getByRole("button", { name: "Carregar mais" }).click();
  await expect(t.getByRole("button", { name: /^Abrir a nota de / })).toHaveCount(27);
  await expect(t.getByRole("button", { name: "Carregar mais" })).toHaveCount(0);

  // datas livres: só novembro de 2026
  await t.getByRole("group", { name: "Período" }).getByRole("button", { name: "Escolher datas" }).click();
  await t.getByLabel("De", { exact: true }).fill("2026-11-01");
  await t.getByLabel("Até", { exact: true }).fill("2026-11-30");
  await expect(t.getByRole("heading", { name: "11 notas" })).toBeVisible();
  // período sem notas
  await t.getByLabel("De", { exact: true }).fill("2025-01-01");
  await t.getByLabel("Até", { exact: true }).fill("2025-01-31");
  await expect(t.getByText("Nenhuma nota nesse período")).toBeVisible();
  await t.getByRole("button", { name: "Ver todas as notas" }).click();
  await expect(t.getByRole("heading", { name: "27 notas" })).toBeVisible();

  // abrir uma nota que não é a de exemplo traz a loja dela
  await t.getByRole("button", { name: "Abrir a nota de Hortifruti Pé de Fruta" }).first().click();
  await expect(page).toHaveURL(/\/resultado$/);
  await expect(page.getByRole("heading", { name: /Hortifruti Pé de Fruta/ })).toBeVisible();
});

test("exportar CSV das notas: uma linha por item, pronto para o Excel", async ({ page, isMobile }) => {
  await page.goto("/entrar");
  await page.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  await irParaNotas(page, isMobile);
  const t = tela(page);
  await t.getByRole("group", { name: "Período" }).getByRole("button", { name: "Escolher datas" }).click();
  await t.getByLabel("De", { exact: true }).fill("2026-12-14");
  await t.getByLabel("Até", { exact: true }).fill("2026-12-16");
  await expect(t.getByRole("heading", { name: "2 notas" })).toBeVisible();
  const [download] = await Promise.all([page.waitForEvent("download"), t.getByRole("button", { name: "Exportar CSV" }).click()]);
  expect(download.suggestedFilename()).toBe("notinha-notas-2026-12-14-a-2026-12-16.csv");
  const texto = (await download.createReadStream()).toArray().then((p) => Buffer.concat(p).toString("utf8"));
  const csv = await texto;
  expect(csv.charCodeAt(0)).toBe(0xfeff);
  const linhas = csv.slice(1).trim().split("\r\n");
  expect(linhas[0]).toBe("data;loja;cnpj;numero;item;nome;categoria;ncm;quantidade;unidade;valor_unitario;valor_total;imposto_hoje;imposto_2027");
  expect(linhas).toHaveLength(1 + 16);
  expect(linhas[1]).toMatch(/^14\/12\/2026;Mercado Girassol;/);
  expect(linhas[1]).toContain(";27,90;");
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
