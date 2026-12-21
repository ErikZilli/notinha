// Prints do mockup e do app lado a lado: node e2e/prints.mjs (com o dev server rodando na 3000)
import { chromium } from "@playwright/test";
import path from "node:path";
import { pathToFileURL } from "node:url";

const out = path.resolve("e2e/prints");
const mock = pathToFileURL(path.resolve("../design/mockup.html")).href;
const larguras = [1440, 390];
const browser = await chromium.launch();

for (const w of larguras) {
  const ctx = await browser.newContext({ viewport: { width: w, height: w > 500 ? 900 : 844 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  // mockup
  for (const tela of ["ler", "resultado", "gastos"]) {
    await page.goto(`${mock}#${tela}`);
    await page.reload();
    await page.waitForTimeout(tela === "ler" ? 6500 : 2000);
    await page.screenshot({ path: `${out}/mockup-${tela}-${w}.png`, fullPage: true });
  }
  // app
  await page.goto("http://localhost:3000/entrar");
  await page.screenshot({ path: `${out}/app-entrar-${w}.png`, fullPage: true });
  await page.getByRole("button", { name: /Testar sem cadastro/ }).click();
  await page.getByRole("heading", { name: /Pronto\./ }).waitFor({ timeout: 20000 });
  await page.waitForTimeout(600);
  await page.screenshot({ path: `${out}/app-ler-${w}.png`, fullPage: true });
  await page.getByRole("button", { name: "Ver resultado" }).click();
  await page.waitForURL(/resultado/);
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${out}/app-resultado-${w}.png`, fullPage: true });
  await page.goto("http://localhost:3000/gastos");
  await page.getByRole("heading", { name: "Preço do mesmo produto" }).waitFor();
  await page.waitForTimeout(1800);
  await page.screenshot({ path: `${out}/app-gastos-${w}.png`, fullPage: true });
  await ctx.close();
}
await browser.close();
console.log("prints em", out);
