const TOKEN_COOKIE_NAME = 'access_token'
const TOKEN_MAX_AGE_SECONDS = 60 * 60 * 24 * 8

export function getToken(): string | null {
  if (!import.meta.client) return null
  const prefix = `${TOKEN_COOKIE_NAME}=`
  const raw = document.cookie
    .split(';')
    .map(part => part.trim())
    .find(part => part.startsWith(prefix))
  if (!raw) return null
  const value = decodeURIComponent(raw.slice(prefix.length))
  return value || null
}

export function setToken(token: string): void {
  if (!import.meta.client) return
  document.cookie = `${TOKEN_COOKIE_NAME}=${encodeURIComponent(token)}; Path=/; Max-Age=${TOKEN_MAX_AGE_SECONDS}; SameSite=Lax`
}

export function clearToken(): void {
  if (!import.meta.client) return
  document.cookie = `${TOKEN_COOKIE_NAME}=; Path=/; Max-Age=0; SameSite=Lax`
}
