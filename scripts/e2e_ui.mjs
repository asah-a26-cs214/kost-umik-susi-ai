import { chromium } from "playwright";
import fs from "node:fs";

const BASE = process.env.BASE_URL || "http://127.0.0.1:8000";
const results = [];
const consoleErrors = [];
const expectedNetworkErrors = [];

function record(name, ok, detail = "") {
  results.push({ name, ok, detail });
  console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? `: ${detail}` : ""}`);
}

async function noHorizontalOverflow(page) {
  return page.evaluate(
    () => document.documentElement.scrollWidth <= window.innerWidth + 1,
  );
}

const defaultChrome = `${process.env.HOME}/Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing`;
const executablePath =
  process.env.CHROME_PATH || (fs.existsSync(defaultChrome) ? defaultChrome : undefined);
const browser = await chromium.launch({ headless: true, executablePath });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
page.on("console", (message) => {
  if (message.type() === "error") {
    if (/400|422|Bad Request|Unprocessable/i.test(message.text())) expectedNetworkErrors.push(message.text());
    else consoleErrors.push(message.text());
  }
});
page.on("pageerror", (error) => consoleErrors.push(String(error)));

await page.goto(BASE, { waitUntil: "networkidle" });
await page.waitForSelector(".room-card", { timeout: 15000 });
record("desktop load", true, `${await page.locator(".room-card").count()} kartu kamar`);
record("desktop no horizontal overflow", await noHorizontalOverflow(page));
await page.screenshot({ path: "reports/ui_desktop_chat.png", fullPage: true });

const bodyText = await page.locator("body").innerText();
record("no em dash in UI text", !bodyText.includes("—"));
const unnamedControls = await page.evaluate(
  () =>
    [...document.querySelectorAll("button, a[href]")].filter(
      (element) =>
        !(
          element.innerText.trim() ||
          element.getAttribute("aria-label") ||
          element.getAttribute("title")
        ),
    ).length,
);
record("all controls have accessible names", unnamedControls === 0, `${unnamedControls} tanpa nama`);
const unlabeledFields = await page.evaluate(
  () =>
    [...document.querySelectorAll("input:not([type=hidden]), select, textarea")].filter(
      (element) => !(element.labels && element.labels.length) && !element.getAttribute("aria-label"),
    ).length,
);
record("all form fields have labels", unlabeledFields === 0, `${unlabeledFields} tanpa label`);
const nonPointerControls = await page.evaluate(
  () =>
    [...document.querySelectorAll("button, a[href], label")]
      .filter((element) => window.getComputedStyle(element).cursor !== "pointer")
      .map((element) => element.tagName + ":" + element.textContent.trim().slice(0, 20)),
);
record("all controls show pointer cursor", nonPointerControls.length === 0, nonPointerControls.join(", "));
const duplicateIds = await page.evaluate(() => {
  const ids = [...document.querySelectorAll("[id]")].map((element) => element.id);
  return ids.filter((id, index) => ids.indexOf(id) !== index);
});
record("no duplicate IDs", duplicateIds.length === 0, duplicateIds.join(", "));
const documentMeta = await page.evaluate(() => ({
  lang: document.documentElement.lang,
  title: document.title,
  h1: document.querySelectorAll("h1").length,
  header: document.querySelectorAll("header").length,
  nav: document.querySelectorAll("nav").length,
  main: document.querySelectorAll("main").length,
  footer: document.querySelectorAll("footer").length,
}));
record("document metadata and landmarks",
  documentMeta.lang === "id" &&
    documentMeta.title.length > 0 &&
    documentMeta.h1 === 1 &&
    documentMeta.header > 0 &&
    documentMeta.nav > 0 &&
    documentMeta.main > 0 &&
    documentMeta.footer > 0,
  JSON.stringify(documentMeta),
);

await page.locator("#open-chat").click();
const focusedAfterOpen = await page.evaluate(() => document.activeElement?.id);
record("open chat focuses message input", focusedAfterOpen === "chat-message", focusedAfterOpen);

const healthText = await page.locator("#health-badge").innerText();
record("health badge", /online|degraded/i.test(healthText), healthText);

await page.locator('[data-filter="tersedia"]').click();
const availableCards = await page.locator(".room-card").count();
record("filter tersedia", availableCards > 0, `${availableCards} kartu`);

await page.locator(".room-card [data-room-ask]").first().click();
const chatValue = await page.locator("#chat-message").inputValue();
record("room to chat", chatValue.length > 10, chatValue.slice(0, 60));

await page.locator("#chat-submit").click();
await page.waitForFunction(
  () => {
    const bubbles = document.querySelectorAll('.chat-bubble[data-role="assistant"]');
    const last = bubbles[bubbles.length - 1];
    return last && !last.textContent.includes("Menunggu jawaban") && last.textContent.length > 20;
  },
  { timeout: 20000 },
);
const assistantText = await page.locator('.chat-bubble[data-role="assistant"]').last().innerText();
record("chat answer", assistantText.length > 30, assistantText.slice(0, 90).replaceAll("\n", " "));
const sourceCount = await page.locator(".chat-meta .source-button").count();
record("chat sources rendered", sourceCount > 0, `${sourceCount} sumber`);
if (sourceCount > 0) {
  await page.locator(".chat-meta .source-button").first().click();
  const dialogOpen = await page.locator("#source-dialog[open]").count();
  record("source dialog opens", dialogOpen === 1);
  await page.keyboard.press("Escape");
  const dialogClosed = await page.locator("#source-dialog[open]").count();
  record("source dialog closes with Escape", dialogClosed === 0);
}

await page.locator("#chat-reset").click();
const resetLog = await page.locator("#chat-log").innerText();
record(
  "chat reset starts a new session",
  resetLog.includes("Halo, saya asisten") && !resetLog.includes("Sumber:"),
  resetLog.slice(0, 80).replaceAll("\n", " "),
);

await page.locator("#tab-price").click();
await page.locator("#price-subdistrict").fill("Sukolilo");
await page.locator("#price-size").fill("12");
await page.locator("#price-submit").click();
await page.waitForSelector("#price-result .price-figure", { timeout: 20000 });
const priceText = await page.locator("#price-result .price-figure").innerText();
record("price prediction", /Rp/.test(priceText), priceText);
await page.screenshot({ path: "reports/ui_desktop_price.png", fullPage: true });

await page.locator("[data-load-room]").first().click();
const loadedSize = await page.locator("#price-size").inputValue();
record("load room to simulator", loadedSize.length > 0, loadedSize);

await page.locator("#tab-intent").click();
await page.locator("#intent-text").fill("Jam malam tutup jam berapa?");
await page.locator("#intent-submit").click();
await page.waitForFunction(
  () => document.querySelector("#intent-result")?.textContent.includes("tanya_aturan"),
  { timeout: 20000 },
);
const intentText = await page.locator("#intent-result").innerText();
record("intent classification", intentText.includes("tanya_aturan"), intentText.slice(0, 80).replaceAll("\n", " "));

await page.locator("#intent-compare").click();
await page.waitForFunction(
  () => document.querySelector("#intent-result")?.textContent.includes("gemini_zero_shot"),
  { timeout: 30000 },
);
const compareText = await page.locator("#intent-result").innerText();
record("intent compare three modes", compareText.includes("local_tfidf"), compareText.slice(0, 100).replaceAll("\n", " "));
await page.screenshot({ path: "reports/ui_desktop_intent.png", fullPage: true });

await page.locator("#tab-diagnostics").click();
await page.locator("#health-refresh").click();
await page.waitForFunction(
  () => document.querySelector("#health-detail")?.textContent.includes("Model harga"),
  { timeout: 15000 },
);
record("health detail", true);

await page.locator("#retrieval-form").locator("button[type=submit]").click();
await page.waitForFunction(
  () => document.querySelector("#retrieval-result")?.textContent.includes("room:"),
  { timeout: 15000 },
);
record("retrieval inspector", true);

await page.locator("#ooc-run").click();
await page.waitForFunction(
  () => document.querySelector("#ooc-result")?.textContent.includes("dari 10 pertanyaan"),
  { timeout: 60000 },
);
const oocText = await page.locator("#ooc-result").innerText();
record("out-of-context batch", /10 dari 10|9 dari 10|8 dari 10/.test(oocText), oocText.slice(0, 80));

await page.locator("[data-ooc-detail]").first().click();
await page.waitForSelector("#response-dialog[open]", { timeout: 10000 });
const responseDetail = await page.locator("#response-dialog-body").innerText();
record(
  "out-of-context detail shows actual response",
  responseDetail.includes("Respons aktual") &&
    responseDetail.includes("Intent") &&
    responseDetail.length > 120,
  responseDetail.slice(0, 100).replaceAll("\n", " "),
);
await page.waitForTimeout(250);
await page.screenshot({ path: "reports/ui_ooc_detail.png" });
record("OOC detail screenshot", fs.existsSync("reports/ui_ooc_detail.png"));
await page.keyboard.press("Escape");
record(
  "response dialog closes with Escape",
  (await page.locator("#response-dialog[open]").count()) === 0,
);

await page.locator('[data-simulate="timeout"]').click();
await page.waitForFunction(
  () => document.querySelector("#failure-result")?.textContent.includes("Fallback:"),
  { timeout: 20000 },
);
const failureText = await page.locator("#failure-result").innerText();
record("timeout simulation", failureText.includes("Fallback: aktif"), failureText.slice(0, 80).replaceAll("\n", " "));

await page.locator("#invalid-input-test").click();
await page.waitForFunction(
  () => document.querySelector("#failure-result")?.textContent.includes("Input kosong ditolak"),
  { timeout: 15000 },
);
record("invalid input test", true);
await page.screenshot({ path: "reports/ui_desktop.png", fullPage: true });
record("desktop screenshot", fs.existsSync("reports/ui_desktop.png"));

await page.setViewportSize({ width: 390, height: 844 });
await page.reload({ waitUntil: "networkidle" });
await page.waitForSelector(".room-card", { timeout: 15000 });
record("mobile load", true, `${await page.locator(".room-card").count()} kartu`);
record("mobile no horizontal overflow", await noHorizontalOverflow(page));
const mobileNavVisible = await page.locator("nav.fixed").isVisible();
record("mobile bottom nav visible", mobileNavVisible);
await page.screenshot({ path: "reports/ui_mobile.png", fullPage: true });
record("mobile screenshot", fs.existsSync("reports/ui_mobile.png"));

await page.setViewportSize({ width: 320, height: 720 });
await page.reload({ waitUntil: "networkidle" });
await page.waitForSelector(".room-card", { timeout: 15000 });
record("320px no horizontal overflow", await noHorizontalOverflow(page));
await page.screenshot({ path: "reports/ui_mobile_320.png", fullPage: true });

await page.locator("body").click({ position: { x: 2, y: 2 } });
await page.keyboard.press("Tab");
const focusState = await page.evaluate(() => {
  const active = document.activeElement;
  const style = window.getComputedStyle(active);
  return {
    tag: active?.tagName,
    outlineStyle: style.outlineStyle,
    outlineWidth: style.outlineWidth,
  };
});
record(
  "keyboard focus visible",
  focusState.tag !== "BODY" && focusState.outlineStyle !== "none" && focusState.outlineWidth !== "0px",
  JSON.stringify(focusState),
);

record("no console errors", consoleErrors.length === 0, consoleErrors.join(" | ").slice(0, 300));
record(
  "expected 400 from invalid input test",
  expectedNetworkErrors.length > 0,
  `${expectedNetworkErrors.length} respons validasi`,
);

fs.writeFileSync(
  "reports/ui_e2e_results.json",
  JSON.stringify({ base: BASE, results, consoleErrors, expectedNetworkErrors }, null, 2),
);

await browser.close();
const failed = results.filter((item) => !item.ok);
console.log(`\nSUMMARY ${results.length - failed.length}/${results.length} PASS`);
if (failed.length) process.exitCode = 1;
