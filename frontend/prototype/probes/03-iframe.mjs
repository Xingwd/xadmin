// 原型验证脚本 3：iframe 菜单在两条路里的表达 + 最终回归。
import { chromium } from 'playwright-core'

const BASE = 'http://localhost:3200'
const EXE = `${process.env.HOME}/Library/Caches/ms-playwright/chromium_headless_shell-1208/chrome-headless-shell-mac-arm64/chrome-headless-shell`
const browser = await chromium.launch({ executablePath: EXE })

async function run(label, { scheme, bMode = 'guarded', identity = 'admin', path }) {
  const c = await browser.newContext()
  await c.addCookies([
    { name: 'prototype_identity', value: identity, url: BASE },
    { name: 'prototype_b_mode', value: bMode, url: BASE },
  ])
  const page = await c.newPage()
  const ev = []
  page.on('console', m => { if (m.text().startsWith('[PROTOTYPE')) ev.push(m.text()) })
  page.on('pageerror', e => ev.push(`[PAGEERROR] ${e.message}`))
  await page.goto(BASE + path, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(1500)
  const h2 = await page.locator('h2').first().textContent().catch(() => null)
  const iframes = await page.locator('iframe').count()
  console.log(`\n=== ${label} ===`)
  console.log(`URL: ${page.url()}  H2: ${h2?.trim() ?? '(none)'}  iframes: ${iframes}`)
  for (const e of ev) console.log('  ' + e)
  await c.close()
}

await run('A · iframe 菜单', { scheme: 'a', path: '/a/system/embedded' })
await run('B · iframe 菜单', { scheme: 'b', path: '/b/system/embedded' })
await run('B · 受限用户 iframe（应 404）', { scheme: 'b', identity: 'viewer', path: '/b/system/embedded' })

await browser.close()
