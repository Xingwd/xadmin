# 研究：生成的 API 客户端在 Nuxt 里怎么落地

> 对应 issue #31。所有结论都标注来源：`[doc]` 指上游官方文档/GitHub 源码，`[实测]` 指本机按文中命令实际跑出来的结果。
> 版本核对时间：2026-12-16。`npm view @hey-api/openapi-ts version` = **0.99.0**（dist-tag `latest`），`0.97.3` 是上游 full-stack-fastapi-template 当前锁定的版本。

---

## 0. 结论摘要

| 问题 | 结论 |
| --- | --- |
| 用哪个 client | **`@hey-api/client-fetch`**。`legacy/axios` 在 0.97 已被删除，且删除方式是**静默产出 0 个文件**，不是报错。 |
| SDK 形态 | 库默认是**函数式 flat**（可 tree-shake）；**本项目建议 `byTags` + `methods: 'static'`**，因为它能把 `UsersService.readUsers` 调用点原样保留（见 §6.0）。`asClass` 在 0.97 仍可用但已 `@deprecated`。 |
| baseURL / token 注入 | **Nuxt client-only 插件里 `client.setConfig()`**；值来自 `runtimeConfig.public.apiBase`（可被 `NUXT_PUBLIC_API_BASE` 覆盖）。 |
| 401/403 | 用 **`client.interceptors.response.use`**。**不要** catch 抛出的 error 去判状态码（抛出的是响应 body，没有 status），**也不要**用 `onResponse`（那是 ofetch 的选项，fetch client 上静默不触发）。 |
| 生成物位置 | **`frontend/app/client`**，用 `~/client` 导入。不要放 `shared/`。 |
| 是否进 git | **进 git**。把 pre-commit 换成 **CI 里的“重生成 + `git diff --exit-code` 漂移检查”**。spec 文件 `openapi.json` 继续保持 gitignore。 |
| `@hey-api/nuxt` 模块 | **本阶段不用**。它默认注入 `@hey-api/client-nuxt`（peer 声明 `nuxt < 4`），且在显式指定别的 client 时会生成**两个** client 实例。 |

---

## 1. 现状与契约（迁移前）

当前 `frontend/openapi-ts.config.ts`：

```ts
plugins: [
  'legacy/axios',
  { name: '@hey-api/sdk', asClass: true, operationId: true,
    classNameBuilder: '{{name}}Service', methodNameBuilder: (op) => ... },
  { name: '@hey-api/schemas', type: 'json' },
]
```

生成物（`frontend/src/client`，共 10 个文件，已进 git）是 **openapi-typescript-codegen 风格的 legacy 输出**：

- `core/OpenAPI.ts` 暴露 `OpenAPI.BASE` / `OpenAPI.TOKEN` / `OpenAPI.interceptors`，`main.ts` 靠它装配。
- `sdk.gen.ts` 是 `UsersService.readUsers(...)` 这类**静态类方法**，返回 `CancelablePromise<Body>`——**响应体直接返回，没有 `.data` 包装**。
- 错误靠 `ApiError` 类（携带 `url` / `status` / `body`）。

`frontend/src/main.ts` 的装配方式：

```ts
OpenAPI.BASE = getUrl()
OpenAPI.TOKEN = async () => Local.get(ACCESS_TOKEN) || ''
OpenAPI.interceptors.response.use((response) => { /* 401 → login, 403 → noPower */ })
```

这三个符号（`OpenAPI`、`CancelablePromise`、`ApiError`）在 0.97 的输出里**全部不存在**。

上游 base 仓库 `full-stack-fastapi-template` 已经切到 0.97.3，其 `openapi-ts.config.ts` 用的是 `@hey-api/client-axios` + `strategy: "byTags"` + `methods: "static"`，并在 `src/main.tsx` 里 `client.setConfig({ baseURL, auth })`。**注意：它的 `auth: () => localStorage.getItem(...)` 只在 SPA/React 下成立，不能照抄到 Nuxt 的 SSR 语境**（本项目 `ssr: false`，见 §3.2）。

---

## 2. 0.73 → 0.97 的破坏性差异清单

### 2.1 版本与运行时门槛

| 项 | 0.73.0 | 0.97.0 | 0.99.0 |
| --- | --- | --- | --- |
| `engines.node` | `^18.18.0 \|\| ^20.9.0 \|\| >=22.10.0` | `>=22.13.0` | `>=22.18.0` |
| `peerDependencies.typescript` | `^5.5.3` | `>=5.5.3 \|\| >=6.0.0 \|\| 6.0.1-rc` | 同左 |
| 模块格式 | CJS + ESM | **仅 ESM**（0.91 起） | 仅 ESM |

来源：`npm view @hey-api/openapi-ts@0.73.0 engines` / `@0.97.0` / `@0.99.0`；迁移说明见 [Migrating §v0.86.0 / §v0.91.0](https://heyapi.dev/docs/openapi/typescript/migrating)。

**额外的坑（`[实测]`）**：`openapi-ts` 0.97.0 + TypeScript **7.0.2** 会直接崩：

```
TypeError: Cannot read properties of undefined (reading 'LineFeed')
    at .../init-EigcXVTH.mjs:4153  (ts.NewLineKind.LineFeed)
```

换成 TS 6.0.3 或 5.9.3 即正常。Nuxt 侧同样要求 TS 6（`vue-tsc` 尚不兼容 TS 7，见 [Nuxt TypeScript 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/3.guide/1.concepts/8.typescript.md)）。**结论：TS 锁 `^6`，不要用 7。**

### 2.2 legacy client 被整体删除

- 0.87.0 的迁移条目只有一句：*"This release removes support for legacy clients and plugins."* — [Migrating §v0.87.0](https://heyapi.dev/docs/openapi/typescript/migrating)
- `[实测]` 在 0.97.0 下把 `legacy/axios` 写进 `plugins` **不报错、不警告**，输出是 `Done! ... (0 files)`，`src/` 目录根本没被创建。这是个静默失败，升级时必须靠“输出文件数”而不是“退出码”来发现。
- 0.73 时代 `legacy/*` 的合法取值是 `legacy/angular | legacy/axios | legacy/fetch | legacy/node | legacy/xhr`（`[实测]`：0.73 包的 dist 里能 grep 到全部 5 个字符串）。

### 2.3 输出文件结构完全变了

0.97 的默认输出（`[实测]` 用本仓库 `frontend/openapi.json` 生成）：

```
src/client/
├── client.gen.ts          # 导出 client 实例（新增）
├── client/                # 客户端 bundle：client.gen.ts / index.ts / types.gen.ts / utils.gen.ts
├── core/                  # auth / bodySerializer / params / pathSerializer / queryKeySerializer / serverSentEvents / types / utils
├── index.ts               # barrel，只 re-export sdk.gen + types.gen
├── sdk.gen.ts
└── types.gen.ts
```

- `client.gen.ts` 是 0.63 引入的，`index.ts` 里**不包含** `client`（`[实测]`：fetch 输出的 `index.ts` 中 `client` 出现 0 次）。要用 client 实例必须 `import { client } from './client/client.gen'`。
- `core/OpenAPI.ts`、`CancelablePromise.ts`、`ApiError.ts` 是 legacy 专属，0.97 不再生成。来源：[Output](https://heyapi.dev/docs/openapi/typescript/output)、[Migrating §v0.63.0](https://heyapi.dev/docs/openapi/typescript/migrating)。

### 2.4 SDK：`asClass` → `operations.strategy`

0.97 的 `@hey-api/sdk` 类型声明里，`asClass` / `classNameBuilder` / `classStructure` / `instance` / `methodNameBuilder` / `operationId` 全部标了 `@deprecated`，统一迁到 `operations: { strategy, containerName, methods, nesting, methodName, nestingDelimiters }`：

| 旧 | 新 |
| --- | --- |
| `asClass: true` | `operations: { strategy: 'byTags' }` 或 `'single'` |
| `classNameBuilder: '{{name}}Service'` | `operations: { containerName: '{{name}}Service' }` |
| `methodNameBuilder(op)` | `operations: { methodName: (name: string) => ... }` |
| `operationId: true` | `operations: { nesting: 'operationId' }` |
| `classStructure` | `operations: { nesting: 'operationId' }` |

来源：[Migrating](https://heyapi.dev/docs/openapi/typescript/migrating)、[SDK 插件文档 §Output](https://heyapi.dev/docs/openapi/typescript/plugins/sdk)、以及 `[实测]` 0.97.0 `dist/index.d.mts` 中的 `@deprecated` 注释。

**命名注意（`[实测]`）**：`methodName` 的函数签名**只拿到 name 字符串**，不是 operation 对象。上游模板里的

```ts
methodName: (name: string): string => name.replace(/^[^-]*-/, ''),
```

是唯一可靠的形态。如果照 0.73 的写法传 `(operation) => operation.name`，openapi-ts 不报错，但会生成 `public static ''(...)` / `public static 2(...)` 这种**语法上能过、语义全错**的方法名。

本项目 spec 的 `operationId` 形如 `users-read_users`、`login-access_token`，因此：

```ts
{ strategy: 'byTags', containerName: '{{name}}Service', methods: 'static',
  methodName: (name: string) => name.replace(/^[^-]*-/, '') }
```

生成结果与旧的 `UsersService.readUsers` **完全对齐**（`[实测]` 输出 `class UsersService { static readUsers ... }`），迁移期调用点可以基本不动。

### 2.5 请求参数形状变了

`[实测]` 由本仓库 spec 生成：

```ts
// 0.73（旧）
export type RolesCreateRoleData = { requestBody: RoleCreate }
// 0.97
export type RolesCreateRoleData = {
  body: RoleCreate
  path?: never
  query?: never
  url: '/api/v1/roles/'
}
```

`url` 由 SDK 函数自己填，调用方不用传。默认 `paramsStructure` 是 `grouped`（参数按 `body` / `path` / `query` 分组），另一个取值是 `flat`（合并成一个对象）。来源：[SDK 插件文档](https://heyapi.dev/docs/openapi/typescript/plugins/sdk) 中 `paramsStructure` 的类型注释。

### 2.6 响应信封与错误语义（最容易踩的一条）

`throwOnError` 在 0.63 就已从 `sdk` 挪到 **client 插件**（["Not every client can be configured to throw on error"](https://heyapi.dev/docs/openapi/typescript/migrating)）。

`[实测]` 在 0.97.0 + `client-fetch` 下，对一个返回 `403 {"detail":"nope"}` 的真实 HTTP 服务：

| 配置 | 返回值 / 抛出的值 |
| --- | --- |
| `throwOnError: true`（默认 `responseStyle: 'fields'`） | 抛出的对象：`typeof === 'object'`，`instanceof Error === false`，`JSON.stringify(e) === {"detail":"nope"}` |
| `throwOnError: false` | 返回 `{ error, request, response }`，其中 `error` 就是解析后的 body、`response.status === 403`、`data === undefined` |
| `throwOnError: true` + `responseStyle: 'data'` | 成功时直接返回 body：`{"data":[...],"total":1}` |

**这条直接推翻旧的 401/403 写法**：旧代码 `OpenAPI.interceptors.response.use` 能吃到一个带 `status` 的 axios 响应；0.97 抛出来的是**裸响应体，没有 status，也不是 Error 子类**。想按状态码分支，只能：

1. `client.interceptors.response.use((response) => { if (response.status === 401) ... })` — `[实测]` 该拦截器收到 `status=403`；
2. 或 `client.interceptors.error.use((error, response) => ...)` — `[实测]` 同样能拿到 `response.status=403`。

**特别提醒**：不要照搬 Nuxt `$fetch` 的 `onResponse` / `onResponseError` 到 fetch client。`[实测]` 在 `setConfig` 里传 `onResponse`，发一个 403 时回调**根本没被调用**（记录变量仍是 `null`），而且 TS 不报错。详见 §3.2 的警告。

类型层面的依据也在生成代码里：`RequestResult` 的 `ThrowOnError extends true` 分支只返回 `{ data, request, response }`；`false` 分支才带 `error` 判别式联合。（`[实测]` 阅读 `src/client/client/types.gen.ts`）

### 2.7 `auth` 只挂在声明了 security 的接口上

`[实测]`：配 `auth: () => 'tok'` 后，`loginAccessToken`（`POST /api/v1/login/access-token`）**没有** `Authorization` 头，`usersReadUsers` / `usersReadUserMe` 都是 `Bearer tok`。这与文档措辞一致：*"The returned value will be attached only to requests that require auth."* — [SDK 插件文档 §Auth](https://heyapi.dev/docs/openapi/typescript/plugins/sdk)。

---

## 3. baseURL 与 token 应该放在哪

### 3.1 值得否掉的选项

- **`client-nuxt` 的 `$fetch` 拦截器风格**：`@hey-api/client-nuxt@0.4.2` 的 `peerDependencies` 是 `nuxt: ">= 3.0.0 < 4"`（`[实测]` `npm view`），官方文档标题直接写 **"Nuxt v3 Client"**（[clients/nuxt](https://heyapi.dev/docs/openapi/typescript/clients/nuxt)）。本项目要 Nuxt 4，排除。
- **把 Nuxt 的 `$fetch` 塞进 fetch client 的 `fetch` 选项**：`[实测]` 会炸 `TypeError: response.text is not a function` —— hey-api 的 fetch client 期望拿到原生 `Response`，而 Nuxt `$fetch` 是 **ofetch**，返回的是**已解析的 body**（[Nuxt `$fetch` 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/4.api/3.utils/%24fetch.md)）。两者不是同一个契约。
- **`@hey-api/nuxt` 模块**（见 §5.3）：能自动配 `#hey-api` 别名和 auto-import，但会强制注入 `client-nuxt`。

### 3.2 推荐：`runtimeConfig.public` 存值 + client-only 插件注入

**值放哪**：`nuxt.config.ts` 的 `runtimeConfig.public`，因为它可以被 `NUXT_PUBLIC_API_BASE` 在运行时覆盖，且类型会进生成配置 —— 见 [Nuxt Runtime Config 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/3.guide/6.going-further/10.runtime-config.md)（"Only a specially-named environment variable can override a runtime config property... uppercase `NUXT_`"）。

**注入放哪**：`app/plugins/` 下的 client-only 插件。Nuxt 会在创建 Vue 应用时自动注册 `app/plugins/` 顶层的文件，`.client` 后缀限定只在浏览器跑（[Nuxt plugins 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/1.app/1.plugins.md)）。插件里能安全调用 `useRuntimeConfig()` / `useCookie()` / `useRouter()`。

`app/plugins/00.hey-api.client.ts`：

```ts
import { client } from '~/client/client.gen'

export default defineNuxtPlugin(() => {
  const config = useRuntimeConfig()
  const router = useRouter()

  client.setConfig({
    baseUrl: config.public.apiBase,
    // token 只在声明了 security 的接口上附加
    auth: () => String(useCookie('access_token').value ?? ''),
  })

  // 401/403 必须走拦截器：抛出的 error 没有 status
  client.interceptors.response.use(async (response) => {
    if (response.status === 401) {
      await router.push({ name: 'login' })
    } else if (response.status === 403) {
      await router.push({ name: 'no-power' })
    }
    return response
  })
})
```

> ⚠️ **不要用 `setConfig({ onResponse })`**。`onResponse` / `onResponseError` 是 **ofetch** 的选项（Nuxt `$fetch` 的），不是 `@hey-api/client-fetch` 的选项。`[实测]` 传 `onResponse` 后发一个 403：`onResponse` 回调**完全没被调用**（`hit = null`），但类型层面不报错 —— 又是一个静默失效。同一个 403 用 `client.interceptors.response.use` 则能拿到 `status = 403`。

`[实测]` 上面这段（`baseUrl` + `auth` + 拦截器）在 `nuxt@4.4.5` + `@hey-api/openapi-ts@0.97.0` 下 `nuxt typecheck` **零错误**；`useAsyncData(() => UsersService.readUsers(...))` 也通过类型检查；`client.interceptors.response.use` 在 403 时确实拿到 `status=403`。

> 关于 `useRuntimeConfig()` 在插件里是否可用：Nuxt 文档明确，composables "cannot be used outside a Nuxt plugin, Nuxt route middleware or Vue setup function"，**插件是合法位置**；但必须**同步调用**（`await` 之后不能再调）——[Nuxt auto-imports 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/3.guide/1.concepts/3.auto-imports.md)。上例中 `useRuntimeConfig()` 与 `useRouter()` 都在插件 setup 的第一步，符合约束。

**为什么不用 `runtimeConfigPath`**：hey-api 提供 `runtimeConfigPath` 让 `client.gen.ts` 在初始化时调用你的 `createClientConfig()`（[fetch client 文档 §Runtime API](https://heyapi.dev/docs/openapi/typescript/clients/fetch)）。它的求值发生在**模块加载期**，此时没有 Nuxt 上下文，拿不到 `useRuntimeConfig()`，更拿不到 `useRouter()`。它适合放静态常量，不适合放本项目需要的 token/router。

`[实测]` 顺便确认了 `runtimeConfigPath` 的路径语义（0.97.0 与 0.97.3 行为一致）：配置里写 `'./src/hey-api.ts'`、`output: './app/client'`，生成的是 `import { createClientConfig } from '../../src/hey-api.ts'` —— 从 `app/client` 往上是 `<root>/src/hey-api.ts`，即**配置值按 cwd（项目根）解析，再按输出目录相对化成 import 路径**。

这里上游文档自相矛盾，值得记一笔：[Migrating §v0.97.0](https://heyapi.dev/docs/openapi/typescript/migrating) 说 "resolve relative to the **output folder**"，而 [0.97.0 CHANGELOG](https://github.com/hey-api/hey-api/blob/main/CHANGELOG.md) 写的是 "relative to the **current working directory** the same way output path works"。`[实测]` 支持后者。落地时把配置文件放在输出目录**之外**、按项目根写路径即可。

### 3.3 关于 `useFetch` / `useAsyncData`

本项目 `ssr: false`（上游票 #38），所以不存在 SSR 数据注水/去重收益。仍然建议用 `useAsyncData(key, () => sdkFn(...))` 而不是裸 await，因为 SDK 函数返回的是**普通 Promise**，直接 `await` 在 setup 里会失去 Nuxt 的 loading/error 状态封装。`[实测]` `useAsyncData` 与生成的 SDK 方法配合类型检查通过。

---

## 4. 生成物放 `app/client` 还是 `shared/`

**结论：`frontend/app/client`。**

Nuxt 4 的目录约定（[Directory Structure](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/index.md)）：

- `app/` 是**应用代码主目录**（pages / components / composables / plugins / utils / app.vue）。
- `shared/` 是「**Vue app 与 server 都能用**」的代码。

为什么不是 `shared/`：

1. `shared/` 的硬约束是 *"Code in the `shared/` directory cannot import Vue app code or server code."*（[shared 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/1.shared.md)）。生成的 client 若用 `client-nuxt`/`client-ofetch`，bundle 里直接 `import { useFetch } from 'nuxt/app'`（`[实测]` 生成物第 3 行），已经越界。
2. `shared/` **只有 `shared/utils/` 和 `shared/types/` 会被 auto-import**，嵌在子目录里的文件必须手动 `#shared/...` 导入（同上）。把 client 放 `shared/client/` 拿不到任何 auto-import 便利。
3. 这份 client 只有 Vue app 用，server 不用 —— 语义上就该在 `app/`。

`app/client` 的实际好处（均 `[实测]`）：

- `~` 别名在 Nuxt 4 指向 `app/`（`.nuxt/tsconfig.app.json` 里 `"~": ["../app"]`），所以 `import { UsersService } from '~/client'`（或 `~/client/sdk.gen`）直接可用。
- `tsconfig.app.json` 的 `include` 是 `../app/**/*`，生成物**自动纳入类型检查**，不需要改任何 tsconfig（这一点很关键 —— Nuxt 明确不建议手改 `tsconfig.json`，见 [tsconfig 文档](https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/3.tsconfig.md)）。
- 与上游模板的 `src/client` 位置一一对应，迁移 diff 好读。

> 反面验证：把生成物放到 `shared/client` 后，`nuxt typecheck` 确实也会检查它（`[实测]` 故意塞一个类型错误能被报出来），所以「能否被检查」不是区分点；区分点是上面 1、2 两条约束和语义归属。

---

## 5. 是否进 git，以及用什么触发重生成

### 5.1 现状

- `frontend/src/client`（10 个文件）**已进 git**。
- `frontend/openapi.json` **被 gitignore**（`frontend/.gitignore:14`），由 `scripts/generate-client.sh` 从后端即时 dump。
- 上游 base 仓库同样：`frontend/src/client`（16 个文件）进 git，`openapi.json` gitignore，并在 `playwright.yml` 里跑 `bash scripts/generate-client.sh`。

### 5.2 推荐：继续进 git + CI 做漂移检查

理由：

- **前端 job 不该依赖 Python/uv**。当前 `ci.yml` 的 `frontend` job 只装 bun；要让前端 `typecheck` / `build` 跑起来，生成物必须已在仓库里。
- 生成物是**可复现的构建产物**，进 git 让 review 能看到 API 契约变化。hey-api 自己对示例代码就是这么做的：他们把生成的示例代码当 snapshot test —— *"Think of generated example code as snapshot tests"*，并在 CI 跑 `pnpm examples:check`，**不一致就失败**（[hey-api developing 文档](https://heyapi.dev/docs/openapi/typescript/community/contributing/developing)）。

具体触发方案（替代被摘除的 pre-commit 钩子，对应票 #36）：

1. **手动 / 显式脚本**：保留 `scripts/generate-client.sh`，开发者在改完后端 schema 后自己跑一次。这是**唯一**的写入路径。
2. **CI 漂移检查 job**（新增）：重生成后 `git diff --exit-code`。这是把 `examples:check` 模式搬过来，能抓住"改了后端忘了重生成"。
3. **不要在 `docker compose watch` 里自动重生成**：会重演 pre-commit 的问题（迁移期反复弄坏旧前端）。

建议的 CI 片段：

```yaml
  client-drift:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - uses: oven-sh/setup-bun@v2
        with: { bun-version: 1.3.14 }
      - run: uv sync
        working-directory: backend
      - run: bun install --frozen-lockfile
      - run: bash scripts/generate-client.sh
      - name: Fail if generated client is out of date
        run: git diff --exit-code -- frontend/app/client
```

配套要改的地方：

- `scripts/generate-client.sh` 里的 `mv openapi.json frontend/` 与 `bun run --filter frontend generate-client` 路径要指向新目录。
- 从 `.pre-commit-config.yaml` 删掉 `generate-frontend-sdk` 钩子，并把 `frontend/src/client` 相关的 `end-of-file-fixer` / `trailing-whitespace` 排除项改成 `frontend/app/client`。
- `AGENTS.md` 里「看到 unstaged client changes 是预期的」这条要删（票 #36 已列入）。
- `frontend/.prettierignore` 与 `frontend/eslint.config.js` 的 `ignores` 目前写的是 `src/client`，要改成 `app/client`（`[实测]` 两个文件当前都是 `src/client`）。

### 5.3 为什么本阶段不引入 `@hey-api/nuxt` 模块

模块能做两件好事：把输出默认放到 `.nuxt/client`、注册 `#hey-api` 别名、并把 `index.ts` 的所有导出 auto-import 进全局（[module.ts 源码](https://github.com/hey-api/hey-api/blob/d6ba11fd9ae4f2b707454940121056fdb505235c/packages/nuxt/src/module.ts)）。但有三个问题：

1. **强制注入 `client-nuxt`**：模块逻辑是「如果用户没显式指定 `@hey-api/client-nuxt`，就追加它」。而 `@hey-api/client-nuxt` 的 peer 上限是 `nuxt < 4`。
2. **显式指定别的 client 会生成两个实例**：`[实测]` 在 `nuxt@4` 下配置 `plugins: [client-fetch, sdk]`，生成的 `client.gen.ts` 里同时出现

   ```ts
   export const client  = createClient(createConfig<ClientOptions2>({ throwOnError: true }))
   // ...下面这段是模块自己追加 client-nuxt 的结果
   export const client2 = createClient(createConfig<ClientOptions2>())
   ```

   而 `sdk.gen.ts` 用的是 `client`，`index.ts` 也不导出 `client2` —— 它是一个**没人用、且丢掉了 `throwOnError: true`** 的死实例。`[实测]` 此时 `client/` 目录最终落盘的是 fetch bundle（不含 `nuxt/app` 或 `$fetch` 引用），所以不会把 ofetch 拖进来；但这个「哪个 bundle 落盘」是插件顺序决定的，不该依赖。根本问题还是 §5.3 第 1 条：不该让模块替你选 client。
3. **`client-nuxt` 在 Nuxt 4 下类型不过**：`[实测]` 0.97.0 与 0.99.0 都在 `client/client.gen.ts:178` 报 `cache: false | RequestCache` 不能赋给 `RequestCache`（Nuxt 4 的 `UseFetchOptions` 把 `cache` 放宽成 `... | false`）。
   另外 `client-nuxt` 的 `ClientOptions` 只有 `{ baseURL?: string }` —— **没有 `throwOnError`**。`[实测]` 给它配 `throwOnError: true` 时，生成器照旧把 `{ throwOnError: true }` 写进 `client.gen.ts`，但 `nuxt typecheck` 直接报 `TS2353: Object literal may only specify known properties`。也就是说这个 client 根本不支持 `throwOnError`，而错误会在类型检查阶段暴露（这点比 fetch client 那些静默失效好）。

如果将来要上这个模块，前置条件是 `@hey-api/client-nuxt` 放开 Nuxt 4 的 peer 并且修掉重复 client。跟踪 issue：[#3192 Nuxt 4 SPA mode support](https://github.com/hey-api/hey-api/issues/3192)（已 closed）、[#4305 useFetch 丢 query](https://github.com/hey-api/hey-api/issues/4305)（仍 open）。

---

## 6. 推荐配置（可直接落地）

### 6.0 先定一个取舍：flat 函数 还是 byTags 静态类

库的默认是 **flat 函数**（`strategy: 'flat'`，可 tree-shake，[SDK 插件文档 §Flat](https://heyapi.dev/docs/openapi/typescript/plugins/sdk)）。但本项目旧代码是 `UsersService.readUsers(...)`，全仓约 20 处调用点。两条路：

| | flat 函数 | byTags + static（推荐） |
| --- | --- | --- |
| 调用 | `usersReadUsers({...})` | `UsersService.readUsers({...})` |
| tree-shaking | ✅ | ❌（官方明说 class 模式不支持） |
| 迁移 diff | 每个调用点都要改 | **调用点几乎不动** |
| 复杂度 | 低 | 需要一个 `methodName` 剥离函数 |

**推荐 byTags + static**：迁移期最重要的是把 0.73→0.97 的语义变化（信封、错误、参数形状）隔离出来验证，而不是同时做一轮全仓重命名。等新前端跑通、再评估要不要换 flat。

### 6.1 `frontend/openapi-ts.config.ts`

```ts
import { defineConfig } from '@hey-api/openapi-ts'

export default defineConfig({
  input: './openapi.json',
  output: {
    path: './app/client',
    // 生成物进 git 且由 prettier 管，避免生成期再格式化一遍产生噪音
    format: false,
    lint: false,
  },
  plugins: [
    // throwOnError 必须在 client 插件上（0.63 起从 sdk 移过来）
    { name: '@hey-api/client-fetch', throwOnError: true },
    {
      name: '@hey-api/sdk',
      // 响应体直出，贴近旧版 CancelablePromise<Body> 的调用习惯
      responseStyle: 'data',
      operations: {
        strategy: 'byTags',
        containerName: '{{name}}Service',
        methods: 'static',
        // 只拿到 name 字符串；把 operationId 的 `<tag>-` 前缀剥掉
        methodName: (name: string) => name.replace(/^[^-]*-/, ''),
      },
    },
    { name: '@hey-api/schemas', type: 'json' },
  ],
})
```

`[实测]` 该配置在 0.97.3 + TS 6.0.3 下从本仓库 spec 生成成功（5 个文件：`client.gen.ts` / `client/` / `core/` / `index.ts` / `sdk.gen.ts` / `types.gen.ts` / `schemas.gen.ts`），产出 `class UsersService { static readUsers }` 等与旧 SDK 同名的接口；放进 `nuxt@4.4.5` 应用后 `nuxt typecheck` 零错误。

### 6.2 依赖

```jsonc
// devDependencies
"@hey-api/openapi-ts": "0.97.3",   // 精确锁版本：官方明确说"pin an exact version"
"typescript": "~6.0.3"             // 不要 7.x：openapi-ts 崩、vue-tsc 也不支持
```

去掉 `@hey-api/client-axios`（0.73 起 client 已内置 bundle，[Migrating §v0.73.0](https://heyapi.dev/docs/openapi/typescript/migrating)）。`[实测]` fetch 输出的 `client/` 与 `core/` **不 import 任何第三方包**，是自包含的。

### 6.3 调用点

```ts
// 旧（0.73）：返回体直出，没有包装
const res = await UsersService.readUsers({ query: {...} })
res.data

// 新（6.1 的配置：responseStyle: 'data' + throwOnError: true）
// 方法名与调用形态不变，返回值仍是模型本体的 JSON
const users = await UsersService.readUsers({ query: { skip: 0, limit: 10 } })
```

`[实测]` 用 6.1 的配置 + 一个返回 `{"data":[{"id":1}],"total":1}` 的真实 HTTP 服务，`UsersService.readUsers({})` 直接 resolve 出该 JSON 对象（不是 `{ data, request, response }` 信封）。

`useAsyncData` 包装：

```ts
const { data, error, status } = await useAsyncData('users', () =>
  UsersService.readUsers({ query: { skip: 0, limit: 10 } }),
)
```

---

## 7. 待办 / 风险

1. **401/403 行为等价性**：旧代码在 401 时 `clearLocalSession()` + 跳登录。新方案要在插件里自行调用清 token / 跳路由，且**不能**依赖 `catch (e) e.response.status`（`[实测]` 抛出值是裸 body），也**不能**用 `onResponse`（`[实测]` 在 4xx 上不触发）。迁移时务必写一个 e2e 覆盖 401 与 403。
2. **token 存储**：旧 `Local`（localStorage + `JSON.stringify`）在 `ssr: false` 下可用。若将来要开 SSR，必须改 cookie（`useCookie`）—— 因为 SSR 期没有 `localStorage`。示例代码用了 `useCookie`（在插件里合法、且 SSR 安全）；纯 SPA 阶段若想沿用旧存储，把 `auth` 换成 `() => Local.get(ACCESS_TOKEN) || ''` 即可，其余不变。
3. **`paramsStructure` 默认是 `grouped`**：旧代码是扁平 path 参数（`{ id, requestBody }`）。迁移调用点时要逐个核对成 `{ path: { id }, body: {...} }`，或评估 `paramsStructure: 'flat'`。
4. **`schemas.gen.ts` 是否还需要**：0.73 的 `@hey-api/schemas` 生成 JSON schema 常量；如果新前端不用，可以整个插件删掉，减少生成噪音。
5. **版本选择**：本文以 0.97.3 为基准（与上游 base 一致）。0.99.0 又带来 plugin duplicates 合并行为、`plugin.symbols → plugin.imports` 等破坏性变更，且 Node 门槛升到 22.18。建议先跟上游对齐到 0.97.3，再单独评估 0.99。

---

## 8. 来源清单

**hey-api（主源，GitHub commit `d6ba11fd9ae4f2b707454940121056fdb505235c`）**

- Migrating（0.63–0.99 全部破坏性变更）：<https://heyapi.dev/docs/openapi/typescript/migrating>
- Fetch client：<https://heyapi.dev/docs/openapi/typescript/clients/fetch>
- OFetch client：<https://heyapi.dev/docs/openapi/typescript/clients/ofetch>
- Nuxt v3 client（peer `< 4` 的证据）：<https://heyapi.dev/docs/openapi/typescript/clients/nuxt>
- SDK 插件（`operations` / `responseStyle` / `auth`）：<https://heyapi.dev/docs/openapi/typescript/plugins/sdk>
- Output（文件结构与 `entryFile`）：<https://heyapi.dev/docs/openapi/typescript/output>
- Get Started（"pin an exact version"、Node 22+）：<https://heyapi.dev/docs/openapi/typescript/get-started>
- `@hey-api/nuxt` 模块源码：<https://github.com/hey-api/hey-api/blob/d6ba11fd9ae4f2b707454940121056fdb505235c/packages/nuxt/src/module.ts>
- 官方 Nuxt 示例配置：<https://github.com/hey-api/hey-api/blob/d6ba11fd9ae4f2b707454940121056fdb505235c/examples/openapi-ts-nuxt/nuxt.config.ts>
- 生成物当 snapshot test / CI 漂移检查：<https://heyapi.dev/docs/openapi/typescript/community/contributing/developing>
- 相关 issue：[#3192](https://github.com/hey-api/hey-api/issues/3192)（Nuxt 4 SPA，closed）、[#4305](https://github.com/hey-api/hey-api/issues/4305)（client-nuxt 丢 query，open）
- 版本 / engines / peerDependencies：<https://registry.npmjs.org/@hey-api/openapi-ts>

**Nuxt（主源，GitHub commit `007acc4c272896fa6e76796694e00105ed074e69`）**

- 目录结构总览（`app/` vs `shared/`）：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/index.md>
- `shared/` 约束与 auto-import 扫描规则：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/1.shared.md>
- `app/plugins/` 注册规则：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/1.app/1.plugins.md>
- Runtime Config：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/3.guide/6.going-further/10.runtime-config.md>
- Auto-imports 与 composable 调用约束：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/3.guide/1.concepts/3.auto-imports.md>
- TypeScript / 项目引用 / TS 6 要求：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/3.guide/1.concepts/8.typescript.md>
- `tsconfig.json` 与 `typescript.tsConfig`：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/2.directory-structure/3.tsconfig.md>
- `$fetch`（ofetch、返回已解析 body、`ignoreResponseError`）：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/4.api/3.utils/%24fetch.md>
- Data fetching / `useAsyncData`：<https://github.com/nuxt/nuxt/blob/007acc4c272896fa6e76796694e00105ed074e69/docs/1.getting-started/12.data-fetching.md>

**本仓库**

- `frontend/openapi-ts.config.ts`、`frontend/src/main.ts`、`frontend/src/utils/storage.ts`、`frontend/src/stores/constant/cacheKey.ts`
- `scripts/generate-client.sh`、`.pre-commit-config.yaml`、`.github/workflows/ci.yml`
- `frontend/.prettierignore`、`frontend/eslint.config.js`（两者都还写着 `src/client`）
