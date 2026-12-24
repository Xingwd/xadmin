export async function unwrapRequest<T>(
  result: Promise<{ data?: T; error?: unknown; response?: Response }>,
  fallbackMessage: string,
): Promise<T> {
  const { data, error, response } = await result
  if (!response?.ok) {
    throw error ?? new Error(fallbackMessage)
  }
  return data as T
}
