// 原型验证脚本 2：补测「登录后跳转」时序与 iframe/外链菜单。
import { chromium } from 'playwright-core'

const BASE = 'http://localhost:3200'
const EXE = `${process.env.HOME}/Library/Caches/ms-playwright/chromium_headless_shell-1208/chrome-headless-shell-mac-arm64/chrome-headless-shell`
const browser = await chromium.launch({ executablePath: EXE })

async function ctx(identity = 'admin', bMode = 'guarded') {
  const c = await browser.newContext()
  await c.addCookies([
    { name: 'prototype_identity', value: identity, url: BASE },
    { name: 'prototype_b_mode', value: bMode, url: BASE },
  ])
  return c
}

function track(page) {
  const out = []
  page.on('console', m => { if (m.text().startsWith('[PROTOTYPE')) out.push(m.text()) })
  page.on('pageerror', e => out.push(`[PAGEERROR] ${e.message}`))
  return out
}

// 场景 1：从 /lab 登录后跳转（SPA 内导航，非硬刷新）
for (const scheme of ['a', 'b']) {
  for (const bMode of ['guarded', 'naive']) {
    if (scheme === 'a' && bMode === 'naive') continue
    const c = await ctx('admin', bMode)
    const page = await c.newPage()
    const ev = track(page)
    await page.goto(`${BASE}/lab`, { waitUntil: 'domcontentloaded' })
    await page.waitForTimeout(1200)
    await page.goto(`${BASE}/${scheme}/system/users`, { waitUntil: 'domcontentloaded' })
    await page.waitForTimeout(1500)
    const h2 = await page.locator('h2').first().textContent().catch(() => null)
    console.log(`\n=== 登录后跳转 ${scheme}/${bMode === 'naive' && scheme === 'b' ? 'naive' : bMode} ===`)
    console.log(`URL: ${page.url()}  H2: ${h2?.trim() ?? '(none)'}`)
    for (const e of ev) console.log('  ' + e)
    await c.close()
  }
}

// 场景 2：外链菜单在两个方案下如何表达（点侧栏）
{
  const c = await ctx()
  const page = await c.newPage()
  const ev = track(page)
  await page.goto(`${BASE}/a/system/users`, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(1200)
  const external = page.locator('a[target="_blank"]').first()
  const [popup] = await Promise.all([
    page.waitForEvent('popup', { timeout: 4000 }).catch(() => null),
    external.click().catch(() => null),
  ])
  console.log('\n=== 外链菜单 ===')
  console.log(`外链 <a target=_blank> 数量: ${await page.locator('a[target="_blank"]').count()}`)
  console.log(`点击后是否新标签页: ${popup ? '是 → ' + popup.url() : '否'}`)
  console.log(`外链绝不进 router（方案无关）: ${!page.url().includes('nuxt.com')}`)
  await c.close()
}

// 场景 3：B 的模式切换（naive → guarded）不重载页面时能否救回
{
  const c = await ctx('admin', 'naive')
  const page = await c.newPage()
  const ev = track(page)
  await page.goto(`${BASE}/b/system/users`, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(1200)
  console.log('\n=== B naive 后能否 SPA 内自救 ===')
  console.log(`当前 URL: ${page.url()}`)
  // Naive 落到 Nuxt 内置 404；此时路由仍未注册，SPA 内再点也没用
  const body = await page.locator('body').innerText()
  console.log(`页面: ${body.replace(/\s+/g, ' ').slice(0, 120)}`)
  await c.close()
}

await browser.close()
