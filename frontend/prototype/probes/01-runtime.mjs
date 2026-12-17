// 原型验证脚本：用真实 Chromium 跑四条场景，抓 console 里的探针。
// 只读，不改仓库。用法：bun <此文件>
import { chromium } from 'playwright-core'

const BASE = 'http://localhost:3200'
const EXE = `${process.env.HOME}/Library/Caches/ms-playwright/chromium_headless_shell-1208/chrome-headless-shell-mac-arm64/chrome-headless-shell`

const browser = await chromium.launch({ executablePath: EXE })

async function newCtx(identity = 'admin', bMode = 'guarded') {
  const ctx = await browser.newContext()
  await ctx.addCookies([
    { name: 'prototype_identity', value: identity, url: BASE },
    { name: 'prototype_b_mode', value: bMode, url: BASE },
  ])
  return ctx
}

function collect(page) {
  const events = []
  page.on('console', (msg) => {
    const text = msg.text()
    if (text.startsWith('[PROTOTYPE')) events.push(text)
  })
  page.on('pageerror', err => events.push(`[PAGEERROR] ${err.message}`))
  return events
}

async function scenario(label, { identity = 'admin', bMode = 'guarded', path }) {
  const ctx = await newCtx(identity, bMode)
  const page = await ctx.newPage()
  const events = collect(page)
  await page.goto(BASE + path, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(1500)
  const heading = await page.locator('h2').first().textContent().catch(() => null)
  const bodyText = (await page.locator('body').innerText()).slice(0, 400).replace(/\s+/g, ' ')
  console.log(`\n=== ${label} ===`)
  console.log(`URL: ${page.url()}`)
  console.log(`H2: ${heading?.trim() ?? '(none)'}`)
  console.log(`BODY: ${bodyText}`)
  console.log('EVENTS:')
  for (const e of events) console.log('  ' + e)
  await ctx.close()
  return { url: page.url(), heading, events }
}

const results = {}
results.a_deeplink = await scenario('A · 硬刷新深链（admin）', { path: '/a/system/users' })
results.a_unknown = await scenario('A · 未注册路径', { path: '/a/system/unknown' })
results.a_forbidden = await scenario('A · 受限用户访问无权限菜单', { identity: 'viewer', path: '/a/system/users' })
results.b_guarded_deeplink = await scenario('B · 硬刷新深链（guarded）', { bMode: 'guarded', path: '/b/system/users' })
results.b_naive_deeplink = await scenario('B · 硬刷新深链（naive）', { bMode: 'naive', path: '/b/system/users' })
results.b_forbidden = await scenario('B · 受限用户无权限（guarded）', { identity: 'viewer', bMode: 'guarded', path: '/b/system/users' })

await browser.close()
console.log('\n\n=== SUMMARY ===')
for (const [k, v] of Object.entries(results)) {
  console.log(`${k}: url=${v.url} h2=${JSON.stringify(v.heading?.trim())}`)
}
