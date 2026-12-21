import { expect, test as base } from "@playwright/test";

/** `page` que falha o teste se a tela deixar erro ou aviso no console (hidratação incluída). */
export const test = base.extend({
  page: async ({ page }, usar) => {
    const msgs: string[] = [];
    page.on("console", (m) => {
      if (m.type() === "error" || m.type() === "warning") msgs.push(`[${m.type()}] ${m.text()}`);
    });
    page.on("pageerror", (e) => msgs.push(`[pageerror] ${e.message}`));
    await usar(page);
    expect(msgs, "console limpo").toEqual([]);
  },
});

export { expect };
