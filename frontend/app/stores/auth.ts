import { defineStore } from 'pinia'
import {
  LoginService,
  UsersService,
  type Body_login_login_access_token,
  type NewPassword,
  type UserPublic,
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
  const user = ref<UserPublic | null>(null)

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

  async function login(email: string, password: string) {
    const body: Body_login_login_access_token = {
      username: email,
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

  async function ensureUser() {
    if (!token.value) {
      return null
    }
    if (user.value) {
      return user.value
    }
    try {
      return await fetchMe()
    } catch {
      clearSession()
      return null
    }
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
