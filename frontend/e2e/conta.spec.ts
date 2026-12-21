import type { Page } from "@playwright/test";
import { expect, test } from "./console";

async function abrirConta(page: Page, isMobile: boolean) {
  if (isMobile) {
    await page.getByRole("button", { name: /^Conta de / }).click();
    await page.getByRole("link", { name: "Minha conta" }).click();
  } else {
    await page.getByRole("link", { name: /^Minha conta:/ }).click();
  }
  await expect(page).toHaveURL(/\/conta$/);
}

// as telas ficam montadas escondidas (React Activity): procurar só dentro da tela atual
const tela = (page: Page) => page.getByRole("region", { name: "Minha conta" });
const entrada = (page: Page) => page.locator("main.auth");

async function cadastrar(page: Page, email: string, senha: string) {
  await page.goto("/entrar");
  const e = entrada(page);
  await e.getByLabel("Nome").fill("Pessoa Teste");
  await e.getByLabel("E-mail").fill(email);
  await e.getByLabel("Senha").fill(senha);
  await e.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await expect(page).toHaveURL(/\/ler$/);
}

test("conta demo: tudo desabilitado, com a explicação", async ({ page, isMobile }) => {
  await page.goto("/entrar");
  await entrada(page).getByRole("button", { name: /Testar sem cadastro/ }).click();
  await expect(page).toHaveURL(/\/ler$/);
  await abrirConta(page, isMobile);
  const c = tela(page);
  await expect(c.getByRole("note")).toContainText("Esta é a conta de demonstração.");
  await expect(c.getByLabel("Nome")).toBeDisabled();
  await expect(c.getByLabel("Senha atual")).toBeDisabled();
  await expect(c.getByRole("button", { name: "Excluir conta e notas" })).toBeDisabled();
  await expect(c.getByText("Esqueceu a senha? Nesta versão de demonstração não há recuperação por e-mail.")).toBeVisible();
});

test("editar nome e e-mail, trocar senha e excluir a conta", async ({ page, isMobile }) => {
  const email = `conta-${Date.now()}-${Math.random().toString(36).slice(2, 6)}@exemplo.com`;
  const novoEmail = email.replace("conta-", "novo-");
  await cadastrar(page, email, "senha-antiga-1");
  await abrirConta(page, isMobile);
  const c = tela(page);
  await expect(c.getByRole("heading", { name: "Pessoa Teste", level: 1 })).toBeVisible();

  // nome não pede senha
  await c.getByLabel("Nome").fill("Pessoa Renomeada");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await expect(c.getByRole("status")).toContainText("Nome salvo.");
  await expect(c.getByRole("heading", { name: "Pessoa Renomeada", level: 1 })).toBeVisible();

  // e-mail pede a senha atual
  await c.getByLabel("E-mail").fill(novoEmail);
  await c.getByLabel(/Senha atual \(para confirmar/).fill("errada-123");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await expect(c.getByRole("alert").filter({ hasText: "A senha atual não confere." })).toBeVisible();
  await c.getByLabel(/Senha atual \(para confirmar/).fill("senha-antiga-1");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await expect(c.getByRole("status")).toContainText("Use o e-mail novo");

  // senha: confirmação diferente, força, senha atual errada e certa
  await c.getByLabel("Senha atual", { exact: true }).fill("senha-antiga-1");
  await c.getByLabel("Nova senha", { exact: true }).fill("curta");
  await expect(c.getByText("Faltam 3 caracteres")).toBeVisible();
  await c.getByLabel("Nova senha", { exact: true }).fill("Girassol#Azul-7391");
  await expect(c.getByText("Muito forte.")).toBeVisible();
  await c.getByLabel("Confirmar nova senha").fill("outra");
  await expect(c.getByText("As senhas não são iguais.")).toBeVisible();
  await expect(c.getByRole("button", { name: "Trocar senha" })).toBeDisabled();
  await c.getByLabel("Confirmar nova senha").fill("Girassol#Azul-7391");
  await c.getByRole("button", { name: "Trocar senha" }).click();
  await expect(c.getByRole("status").filter({ hasText: "Senha trocada." })).toBeVisible();

  // excluir: senha errada, depois certa
  await c.getByLabel("Sua senha, para confirmar").fill("senha-antiga-1");
  await c.getByRole("button", { name: "Excluir conta e notas" }).click();
  await expect(c.getByRole("alert").filter({ hasText: "A senha não confere." })).toBeVisible();
  await c.getByLabel("Sua senha, para confirmar").fill("Girassol#Azul-7391");
  await c.getByRole("button", { name: "Excluir conta e notas" }).click();
  await expect(page).toHaveURL(/\/entrar$/);
  await expect(entrada(page).getByRole("status")).toContainText("Sua conta e suas notas foram excluídas.");

  // a conta não existe mais
  await entrada(page).getByRole("tab", { name: "Entrar" }).click();
  await entrada(page).getByLabel("E-mail").fill(novoEmail);
  await entrada(page).getByLabel("Senha").fill("Girassol#Azul-7391");
  await entrada(page).getByRole("button", { name: "Entrar", exact: true }).last().click();
  await expect(entrada(page).getByRole("alert").filter({ hasText: "E-mail ou senha incorretos." })).toBeVisible();
});
