import { request as playwrightRequest, type APIRequestContext } from '@playwright/test'

export const BASE_URL = process.env.E2E_BASE_URL ?? 'http://localhost:8000'
const API_V1 = `${BASE_URL}/api/v1`

export const FIRST_SUPERUSER = process.env.FIRST_SUPERUSER ?? 'admin@example.com'
export const FIRST_SUPERUSER_PASSWORD = process.env.FIRST_SUPERUSER_PASSWORD ?? 'changethis'

export interface RolePayload {
  id: string
  name: string
  code: string
}

export interface UserPayload {
  id: string
  email: string
  full_name?: string | null
  roles?: RolePayload[] | null
}

export function uniqueSuffix(): string {
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
}

async function loginToken(email: string, password: string): Promise<string> {
  const context = await playwrightRequest.newContext({ baseURL: BASE_URL })
  try {
    const response = await context.post(`${API_V1}/login/access-token`, {
      form: {
        username: email,
        password,
      },
    })
    if (!response.ok()) {
      throw new Error(`login failed: ${response.status()} ${await response.text()}`)
    }
    const body = await response.json() as { access_token: string }
    return body.access_token
  }
  finally {
    await context.dispose()
  }
}

/** 以任意用户令牌创建 API 请求上下文；调用方负责 `dispose()`。 */
export async function userApi(email: string, password: string): Promise<APIRequestContext> {
  const token = await loginToken(email, password)
  return playwrightRequest.newContext({
    baseURL: BASE_URL,
    extraHTTPHeaders: { Authorization: `Bearer ${token}` },
  })
}

/** 以 superuser 令牌创建 API 请求上下文；调用方负责 `dispose()`。 */
export async function superuserApi(): Promise<APIRequestContext> {
  const token = await loginToken(FIRST_SUPERUSER, FIRST_SUPERUSER_PASSWORD)
  return playwrightRequest.newContext({
    baseURL: BASE_URL,
    extraHTTPHeaders: { Authorization: `Bearer ${token}` },
  })
}

export async function createTestRole(
  api: APIRequestContext,
  suffix = uniqueSuffix(),
  overrides: { name?: string, code?: string } = {},
): Promise<RolePayload> {
  const response = await api.post(`${API_V1}/roles/`, {
    data: {
      name: overrides.name ?? `E2E Role ${suffix}`,
      code: overrides.code ?? `e2e_role_${suffix}`,
    },
  })
  if (!response.ok()) {
    throw new Error(`create role failed: ${response.status()} ${await response.text()}`)
  }
  return await response.json() as RolePayload
}

export async function deleteTestRole(api: APIRequestContext, id: string): Promise<void> {
  const response = await api.delete(`${API_V1}/roles/${id}`)
  if (!response.ok() && response.status() !== 404) {
    throw new Error(`delete role failed: ${response.status()} ${await response.text()}`)
  }
}

export async function createTestUser(
  api: APIRequestContext,
  overrides: { email?: string, password?: string, full_name?: string } = {},
): Promise<UserPayload & { password: string }> {
  const suffix = uniqueSuffix()
  const email = overrides.email ?? `e2e_${suffix}@example.com`
  const password = overrides.password ?? 'password123'
  const response = await api.post(`${API_V1}/users/`, {
    data: {
      email,
      password,
      full_name: overrides.full_name ?? `E2E ${suffix}`,
    },
  })
  if (!response.ok()) {
    throw new Error(`create user failed: ${response.status()} ${await response.text()}`)
  }
  const user = await response.json() as UserPayload
  return { ...user, password }
}

/** #46 §5：受限用户用开发环境专用 `/private/users/` 创建，再配置角色与授权。 */
export async function createPrivateUser(
  overrides: { email?: string, password?: string, full_name?: string } = {},
): Promise<UserPayload & { password: string }> {
  const suffix = uniqueSuffix()
  const email = overrides.email ?? `e2e_${suffix}@example.com`
  const password = overrides.password ?? 'password123'
  const context = await playwrightRequest.newContext({ baseURL: BASE_URL })
  try {
    const response = await context.post(`${API_V1}/private/users/`, {
      data: {
        email,
        password,
        full_name: overrides.full_name ?? `E2E ${suffix}`,
      },
    })
    if (!response.ok()) {
      throw new Error(`create private user failed: ${response.status()} ${await response.text()}`)
    }
    const user = await response.json() as UserPayload
    return { ...user, password }
  }
  finally {
    await context.dispose()
  }
}

export async function deleteTestUser(api: APIRequestContext, id: string): Promise<void> {
  const response = await api.delete(`${API_V1}/users/${id}`)
  if (!response.ok() && response.status() !== 404) {
    throw new Error(`delete user failed: ${response.status()} ${await response.text()}`)
  }
}

export async function replaceUserRoles(
  api: APIRequestContext,
  userId: string,
  roleIds: string[],
): Promise<void> {
  const response = await api.put(`${API_V1}/users/${userId}/roles`, {
    data: { role_ids: roleIds },
  })
  if (!response.ok()) {
    throw new Error(`replace user roles failed: ${response.status()} ${await response.text()}`)
  }
}

export async function grantRolePermissions(
  api: APIRequestContext,
  roleId: string,
  codes: string[],
): Promise<void> {
  const permissionsResponse = await api.get(`${API_V1}/permissions/`, {
    params: { limit: 200 },
  })
  if (!permissionsResponse.ok()) {
    throw new Error(`read permissions failed: ${permissionsResponse.status()}`)
  }
  const permissions = await permissionsResponse.json() as {
    data: { id: string, code: string }[]
  }
  const ids = codes.map((code) => {
    const found = permissions.data.find(permission => permission.code === code)
    if (!found) throw new Error(`permission not found: ${code}`)
    return found.id
  })
  const response = await api.put(`${API_V1}/roles/${roleId}/permissions`, {
    data: { permission_ids: ids },
  })
  if (!response.ok()) {
    throw new Error(`grant role permissions failed: ${response.status()} ${await response.text()}`)
  }
}

export interface PermissionPayload {
  id: string
  code: string
  title: string
}

export async function createTestPermission(
  api: APIRequestContext,
  overrides: { code?: string, title?: string, description?: string, menu_id?: string } = {},
): Promise<PermissionPayload> {
  const suffix = uniqueSuffix()
  const code = overrides.code ?? `ui:e2e-${suffix}:view`
  const response = await api.post(`${API_V1}/permissions/`, {
    data: {
      code,
      title: overrides.title ?? `E2E Permission ${suffix}`,
      description: overrides.description ?? null,
      menu_id: overrides.menu_id ?? null,
    },
  })
  if (!response.ok()) {
    throw new Error(`create permission failed: ${response.status()} ${await response.text()}`)
  }
  return await findPermissionByCode(api, code) as PermissionPayload
}

export async function findPermissionByCode(
  api: APIRequestContext,
  code: string,
): Promise<PermissionPayload | null> {
  const response = await api.get(`${API_V1}/permissions/`, {
    params: { quick_search: code, limit: 50 },
  })
  if (!response.ok()) {
    throw new Error(`read permissions failed: ${response.status()} ${await response.text()}`)
  }
  const body = await response.json() as { data: PermissionPayload[] }
  return body.data.find(permission => permission.code === code) ?? null
}

export async function deleteTestPermission(api: APIRequestContext, id: string): Promise<void> {
  const response = await api.delete(`${API_V1}/permissions/${id}`)
  if (!response.ok() && response.status() !== 404) {
    throw new Error(`delete permission failed: ${response.status()} ${await response.text()}`)
  }
}

export interface MenuPayload {
  id: string
  code: string
  title: string
  parent_id?: string | null
  weight?: number
  menu_item_type?: 'tab' | 'iframe' | 'link' | null
  icon?: string | null
  children?: MenuPayload[]
}

export async function createTestMenu(
  api: APIRequestContext,
  overrides: {
    code?: string
    title?: string
    parent_id?: string | null
    weight?: number
    menu_item_type?: 'tab' | 'iframe' | 'link' | null
    path?: string | null
    component?: string | null
    url?: string | null
    icon?: string | null
    visibility_permission_id?: string | null
  } = {},
): Promise<MenuPayload> {
  const suffix = uniqueSuffix()
  const code = overrides.code ?? `e2e.menu-${suffix}`
  const response = await api.post(`${API_V1}/menus/`, {
    data: {
      code,
      title: overrides.title ?? `E2E Menu ${suffix}`,
      parent_id: overrides.parent_id ?? null,
      weight: overrides.weight ?? 0,
      menu_item_type: overrides.menu_item_type === undefined ? 'tab' : overrides.menu_item_type,
      path: overrides.path === undefined ? code : overrides.path,
      component: overrides.component ?? null,
      url: overrides.url ?? null,
      icon: overrides.icon ?? null,
      visibility_permission_id: overrides.visibility_permission_id ?? null,
    },
  })
  if (!response.ok()) {
    throw new Error(`create menu failed: ${response.status()} ${await response.text()}`)
  }
  return await findMenuByCode(api, code) as MenuPayload
}

export async function findMenuByCode(
  api: APIRequestContext,
  code: string,
): Promise<MenuPayload | null> {
  const response = await api.get(`${API_V1}/menus/`, {
    params: { quick_search: code, limit: 100 },
  })
  if (!response.ok()) {
    throw new Error(`read menus failed: ${response.status()} ${await response.text()}`)
  }
  const body = await response.json() as { data: MenuPayload[] }
  return body.data.find(menu => menu.code === code) ?? null
}

export async function deleteTestMenu(api: APIRequestContext, id: string): Promise<void> {
  const response = await api.delete(`${API_V1}/menus/${id}`)
  if (!response.ok() && response.status() !== 404) {
    throw new Error(`delete menu failed: ${response.status()} ${await response.text()}`)
  }
}

/** 删除某用户邮箱快照下的全部操作日志（日志无外键，删除用户后仍会残留）。 */
export async function deleteTestUserLogs(api: APIRequestContext, userEmail: string): Promise<void> {
  const response = await api.get(`${API_V1}/operation-logs/`, {
    params: { user_email: userEmail, limit: 1000 },
  })
  if (!response.ok()) return
  const body = await response.json() as { data: { id: string }[] }
  for (const log of body.data) {
    const deleted = await api.delete(`${API_V1}/operation-logs/${log.id}`)
    if (!deleted.ok() && deleted.status() !== 404) {
      throw new Error(`delete operation log failed: ${deleted.status()}`)
    }
  }
}
