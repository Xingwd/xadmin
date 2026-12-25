import { getApiErrorDetail } from './api-error'

const ERROR_KEY_MAP = new Map<string, string>([
  ['Incorrect password', 'settings.errors.incorrectPassword'],
  [
    'New password cannot be the same as the current one',
    'settings.errors.samePassword',
  ],
  [
    'The user with this email already exists in the system',
    'auth.errors.emailExists',
  ],
  ['User with this email already exists', 'settings.errors.emailTaken'],
  [
    'Super users are not allowed to delete themselves',
    'settings.errors.superuserDelete',
  ],
  ['Invalid token', 'auth.errors.invalidToken'],
  ['Inactive user', 'auth.errors.inactiveUser'],
  ['The user with this username already exists in the system', 'auth.errors.emailExists'],
  ['User with this username already exists', 'settings.errors.emailTaken'],
])

export function accountErrorKey(error: unknown): string {
  const detail = getApiErrorDetail(error)?.trim().replace(/\.$/, '') ?? ''
  return ERROR_KEY_MAP.get(detail) ?? 'auth.errors.unknown'
}
