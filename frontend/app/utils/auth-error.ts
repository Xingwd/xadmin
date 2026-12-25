import { getApiErrorDetail } from './api-error'

export const INVALID_CREDENTIALS_DETAIL = 'Could not validate credentials'

const ERROR_KEY_MAP = new Map<string, string>([
  ['Incorrect username or password', 'auth.errors.invalidCredentials'],
  ['Incorrect email or password', 'auth.errors.invalidCredentials'],
  ['Inactive user', 'auth.errors.inactiveUser'],
  ['Invalid token', 'auth.errors.invalidToken'],
  [
    'The user with this email already exists in the system',
    'auth.errors.emailExists',
  ],
  [INVALID_CREDENTIALS_DETAIL, 'auth.errors.sessionExpired'],
])

export function authErrorKey(error: unknown): string {
  const detail = getApiErrorDetail(error)?.trim().replace(/\.$/, '') ?? ''
  return ERROR_KEY_MAP.get(detail) ?? 'auth.errors.unknown'
}
