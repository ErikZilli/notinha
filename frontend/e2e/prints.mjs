// Prints do mockup e do app lado a lado: node e2e/prints.mjs (com o dev server rodando na 3000)
import { chromium } from "@playwright/test";
import path from "node:path";
import { pathToFileURL } from "node:url";

const out = path.resolve("e2e/prints");
const mock = pathToFileURL(path.resolve("../design/mockup.html")).href;
const larguras = [1440, 390];
const browser = await chromium.launch();
// caret "initial": o padrão do Playwright põe caret-color inline nos inputs e, se o print sai antes
// da hidratação, o React acusa diferença entre servidor e cliente
const foto = (page, nome) => page.screenshot({ path: `${out}/${nome}.png`, fullPage: true, caret: "initial" });

for (const w of larguras) {
  const ctx = await browser.newContext({ viewport: { width: w, height: w > 500 ? 900 : 844 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  // mockup
  for (const tela of ["ler", "resultado", "gastos"]) {
    await page.goto(`${mock}#${tela}`);
    await page.reload();
    await page.waitForTimeout(tela === "ler" ? 6500 : 2000);
    await foto(page, `mockup-${tela}-${w}`);
  }
  // app
  await page.goto("http://localhost:3000/entrar", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: /Testar sem cadastro/ }).waitFor();
  await foto(page, `app-entrar-${w}`);
  await page.getByRole("button", { name: /Testar sem cadastro/ }).click();
  await page.getByRole("heading", { name: /Pronto\./ }).waitFor({ timeout: 20000 });
  await page.waitForTimeout(600);
  await foto(page, `app-ler-${w}`);
  await page.getByRole("button", { name: /Chave de 44 dígitos/ }).click();
  await page.getByRole("button", { name: "NF-e de SP (fictícia)" }).click();
  await page.getByRole("button", { name: "Consultar chave" }).click();
  await page.getByRole("region", { name: "O que a chave revela" }).waitFor();
  await page.waitForTimeout(500);
  await foto(page, `app-chave-parcial-${w}`);
  await page.getByRole("button", { name: "NFC-e do RS (fictícia)" }).click();
  await page.getByRole("button", { name: "Consultar chave" }).click();
  await page.getByRole("heading", { name: /Pronto\./ }).waitFor({ timeout: 20000 });
  await page.waitForTimeout(600);
  await foto(page, `app-chave-completa-${w}`);
  await page.getByRole("button", { name: "Ver resultado" }).click();
  await page.waitForURL(/resultado/);
  await page.waitForTimeout(1500);
  await foto(page, `app-resultado-${w}`);
  await page.goto("http://localhost:3000/gastos");
  await page.getByRole("heading", { name: "Preço do mesmo produto" }).waitFor();
  await page.waitForTimeout(1800);
  await foto(page, `app-gastos-${w}`);
  await ctx.close();
}
await browser.close();
console.log("prints em", out);
