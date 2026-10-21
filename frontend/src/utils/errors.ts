import { isAxiosError } from 'axios'

/** A readable Spanish message from any API error: the API's own `detail`, the first field error, or a generic one. */
export function errorMessage(error: unknown, fallback = 'No se pudo completar la acción. Inténtalo de nuevo.'): string {
  if (!isAxiosError(error)) return fallback
  if (!error.response) return 'No hay conexión con el servidor. Comprueba tu conexión e inténtalo de nuevo.'
  const data = error.response.data as Record<string, unknown> | undefined
  if (data && typeof data === 'object') {
    if (typeof data.detail === 'string') return data.detail
    if (Array.isArray(data.non_field_errors) && data.non_field_errors.length) return String(data.non_field_errors[0])
    for (const value of Object.values(data)) {
      if (Array.isArray(value) && value.length && typeof value[0] === 'string') return value[0]
    }
  }
  if (error.response.status === 429) return 'Demasiados intentos. Espera un poco y vuelve a probar.'
  if (error.response.status >= 500) return 'El servidor ha fallado. Inténtalo de nuevo en unos minutos.'
  return fallback
}

/** Field errors of a 400 response as `{ field: message }`, to show them next to the inputs. */
export function apiFieldErrors(error: unknown): Record<string, string> {
  if (!isAxiosError(error) || error.response?.status !== 400) return {}
  const data = error.response.data as Record<string, unknown> | undefined
  const out: Record<string, string> = {}
  for (const [key, value] of Object.entries(data ?? {})) {
    if (key === 'non_field_errors' || key === 'detail') continue // those are form-level messages, not tied to a field
    if (Array.isArray(value) && typeof value[0] === 'string') out[key] = value[0]
  }
  return out
}
