import { getApiErrorMessage } from '~/utils/session'

export class ApiError extends Error {
  status?: number
  detail: string

  constructor(error: unknown, status?: number) {
    const detail = getApiErrorMessage(error)
    super(detail || 'Request failed')
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}
