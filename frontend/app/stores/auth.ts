import { defineStore } from 'pinia'
import {
  LoginService,
  UsersService,
  type Body_login_login_access_token,
  type NewPassword,
  type UserMePublic,
  type UserRegister,
  type UserUpdateMe,
} from '~/client'

const TOKEN_KEY = 'access_token'

function readStoredToken(): string | null {
  if (typeof localStorage === 'undefined') {
    return null
  }
  return localStorage.getItem(TOKEN_KEY)
}

function writeStoredToken(token: string | null) {
  if (typeof localStorage === 'undefined') {
    return
  }
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(null)
  const user = ref<UserMePublic | null>(null)

  const isAuthenticated = computed(() => Boolean(token.value))

  async function unwrap<T>(
    result: Promise<{ data?: T; error?: unknown; response?: Response }>,
    fallbackMessage: string,
  ): Promise<T> {
    const { data, error, response } = await result
    if (!data || !response?.ok) {
      throw error ?? new Error(fallbackMessage)
    }
    return data
  }

  function restore() {
    token.value = readStoredToken()
  }

  function setToken(value: string) {
    token.value = value
    writeStoredToken(value)
  }

  function clearSession() {
    token.value = null
    user.value = null
    writeStoredToken(null)
  }

  async function login(identifier: string, password: string) {
    const body: Body_login_login_access_token = {
      username: identifier,
      password,
    }
    const data = await unwrap(
      LoginService.loginAccessToken({ body }),
      'Login failed',
    )
    setToken(data.access_token)
  }

  async function signUp(payload: UserRegister) {
    return unwrap(UsersService.registerUser({ body: payload }), 'Sign up failed')
  }

  async function recoverPassword(email: string) {
    return unwrap(
      LoginService.recoverPassword({ path: { email } }),
      'Password recovery failed',
    )
  }

  async function resetPassword(newPassword: string, resetToken: string) {
    const body: NewPassword = {
      token: resetToken,
      new_password: newPassword,
    }
    return unwrap(LoginService.resetPassword({ body }), 'Password reset failed')
  }

  async function fetchMe() {
    const data = await unwrap(
      UsersService.readUserMe(),
      'Failed to load current user',
    )
    user.value = data
    return data
  }

  async function updateMe(payload: UserUpdateMe) {
    const data = await unwrap(
      UsersService.updateUserMe({ body: payload }),
      'Failed to update user',
    )
    user.value = data
    return data
  }

  async function updatePassword(currentPassword: string, newPassword: string) {
    return unwrap(
      UsersService.updatePasswordMe({
        body: {
          current_password: currentPassword,
          new_password: newPassword,
        },
      }),
      'Failed to update password',
    )
  }

  async function deleteMe() {
    return unwrap(UsersService.deleteUserMe(), 'Failed to delete account')
  }

  let pendingUser: Promise<UserMePublic | null> | null = null

  async function loadUser(): Promise<UserMePublic | null> {
    let result = await UsersService.readUserMe()
    // 刷新/导航可能中止在途请求（response 为空），重试后再决定是否跳登录
    for (let attempt = 0; attempt < 2 && !result.response; attempt += 1) {
      await new Promise((resolve) => setTimeout(resolve, 50))
      result = await UsersService.readUserMe()
    }
    if (result.response?.ok && result.data) {
      user.value = result.data
      return result.data
    }
    // 仅在服务端明确拒绝会话时清理 token；中止/网络错误不应把已登录用户踢回登录页。
    const status = result.response?.status
    if (status === 401 || status === 403) {
      clearSession()
    }
    return null
  }

  async function ensureUser() {
    if (!token.value) {
      return null
    }
    // 权限每次从服务端解析：撤权/禁用角色后下一次导航即生效，无需重新登录。
    // 并发调用（中间件与布局同时触发）复用同一个在途请求。
    if (!pendingUser) {
      pendingUser = loadUser().finally(() => {
        pendingUser = null
      })
    }
    return pendingUser
  }

  function logout() {
    clearSession()
  }

  return {
    token,
    user,
    isAuthenticated,
    restore,
    setToken,
    clearSession,
    login,
    signUp,
    recoverPassword,
    resetPassword,
    fetchMe,
    updateMe,
    updatePassword,
    deleteMe,
    ensureUser,
    logout,
  }
})
