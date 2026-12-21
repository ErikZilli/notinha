// Conferência contra o backend real: rodar com o app em modo http na 3000.
// node e2e/http-smoke.mjs
import { chromium } from "@playwright/test";
import path from "node:path";

// a 3000 é a instância de teste do Erik: os testes usam outra porta
const PORTA = process.env.PORT ?? 3001;

const out = path.resolve("e2e/prints");
const b = await chromium.launch();
const log = [];
for (const w of [1440, 390]) {
  const ctx = await b.newContext({ viewport: { width: w, height: w > 500 ? 900 : 844 } });
  const p = await ctx.newPage();
  p.on("console", (m) => ["error", "warning"].includes(m.type()) && log.push(`${w} ${m.type()} ${m.text()}`));
  p.on("pageerror", (e) => log.push(`${w} pageerror ${e.message}`));
  const passo = (t) => console.log(`${w} ok: ${t}`);
  await p.goto(`http://localhost:${PORTA}/entrar`, { waitUntil: "networkidle" });
  const e = p.locator("main.auth");
  const email = `http-${Date.now()}@exemplo.com`;
  await e.getByLabel("Nome").fill("Teste Http");
  await e.getByLabel("E-mail").fill(email);
  await e.getByLabel("Senha").fill("senha-forte-77");
  await e.getByRole("button", { name: "Criar conta", exact: true }).last().click();
  await p.waitForURL(/\/ler/);
  passo("cadastro");
  const gal = p.getByRole("region", { name: /Teste com uma de verdade/ });
  await gal.getByRole("listitem").first().waitFor({ timeout: 15000 });
  passo(`galeria com ${await gal.getByRole("listitem").count()} exemplos`);
  await gal.screenshot({ path: `${out}/http-exemplos-${w}.png` });
  await gal.getByRole("button", { name: /Ler o exemplo: Desenvolvimento de software/ }).click();
  await p.waitForURL(/\/resultado/, { timeout: 30000 });
  await p.getByTestId("imposto-hoje").waitFor();
  await p.waitForTimeout(1200);
  await p.screenshot({ path: `${out}/http-resultado-nfse-${w}.png`, fullPage: true });
  passo(`NFS-e aberta: hoje ${await p.getByTestId("imposto-hoje").innerText()}, 2027 ${await p.getByTestId("imposto-2027").innerText()}`);
  await p.getByRole("button", { name: /presumido/i }).click();
  await p.waitForTimeout(1500);
  passo(`presumido: hoje ${await p.getByTestId("imposto-hoje").innerText()}`);
  // nota salva para a conta: a lista deve ter 1
  await p.goto(`http://localhost:${PORTA}/notas`);
  const t = p.getByRole("region", { name: "Minhas notas" });
  await t.getByRole("heading", { name: /notas?$/ }).first().waitFor({ timeout: 10000 }).catch(() => undefined);
  passo(`notas: ${await t.locator(".card-t h2, .empty h2").first().innerText()}`);
  await t.getByLabel("Buscar por loja ou produto").fill("desenvolvimento");
  await p.waitForTimeout(1200);
  passo(`busca "desenvolvimento": ${await t.locator(".card-t h2, .empty h2").first().innerText()}`);
  await t.getByLabel("Buscar por loja ou produto").fill("");
  await p.waitForTimeout(1000);
  if (await t.getByRole("button", { name: /^Excluir a nota/ }).count()) {
    await t.getByRole("button", { name: /^Excluir a nota/ }).first().click();
    await t.getByRole("button", { name: "Excluir", exact: true }).click();
    await t.getByRole("status").waitFor();
    passo(`excluir: ${await t.getByRole("status").innerText()}`);
  }
  // conta
  await p.goto(`http://localhost:${PORTA}/conta`);
  const c = p.getByRole("region", { name: "Minha conta" });
  await c.getByLabel("Nome").waitFor();
  await c.getByLabel("Nome").fill("Teste Http Renomeado");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await c.getByRole("status").waitFor();
  passo(`nome: ${await c.getByRole("status").innerText()}`);
  await c.getByLabel("E-mail").fill(email.replace("http-", "http2-"));
  await c.getByLabel(/Senha atual \(para confirmar/).fill("errada-000");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await p.waitForTimeout(800);
  passo(`e-mail com senha errada: ${await c.locator(".alert, .okmsg").first().innerText()}`);
  await c.getByLabel(/Senha atual \(para confirmar/).fill("senha-forte-77");
  await c.getByRole("button", { name: "Salvar dados" }).click();
  await p.waitForTimeout(800);
  passo(`e-mail: ${await c.locator(".alert, .okmsg").first().innerText()}`);
  await c.getByLabel("Senha atual", { exact: true }).fill("senha-forte-77");
  await c.getByLabel("Nova senha", { exact: true }).fill("Girassol#Azul-7391");
  await c.getByLabel("Confirmar nova senha").fill("Girassol#Azul-7391");
  await c.getByRole("button", { name: "Trocar senha" }).click();
  await p.waitForTimeout(1000);
  passo(`senha: ${await c.locator("form").nth(1).locator(".alert, .okmsg").first().innerText()}`);
  // a sessão nova continua valendo depois da troca
  await p.goto(`http://localhost:${PORTA}/gastos`);
  await p.waitForTimeout(1500);
  passo(`depois da troca, url ${new URL(p.url()).pathname}`);
  await p.goto(`http://localhost:${PORTA}/conta`);
  await c.getByLabel("Sua senha, para confirmar").fill("Girassol#Azul-7391");
  await c.getByRole("button", { name: "Excluir conta e notas" }).click();
  await p.waitForURL(/\/entrar/);
  passo(`excluir conta: ${await p.locator("main.auth").getByRole("status").innerText()}`);
  // demo
  await p.locator("main.auth").getByRole("button", { name: /Testar sem cadastro/ }).click();
  await p.waitForURL(/\/ler/);
  await p.goto(`http://localhost:${PORTA}/conta`);
  await c.getByRole("note").waitFor();
  passo(`demo: nome desabilitado = ${await c.getByLabel("Nome").isDisabled()}`);
  await p.screenshot({ path: `${out}/http-conta-demo-${w}.png`, fullPage: true });
  await ctx.close();
}
await b.close();
console.log(log.length ? log.join("\n") : "console limpo");
