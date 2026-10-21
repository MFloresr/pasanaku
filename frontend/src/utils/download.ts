import { isAxiosError } from 'axios'
import { errorMessage } from './errors'

/** The file name the server chose (`Content-Disposition: attachment; filename="..."`), or the fallback. */
export function filenameFromDisposition(header: unknown, fallback: string): string {
  if (typeof header !== 'string') return fallback
  const star = /filename\*\s*=\s*UTF-8''([^;]+)/i.exec(header)
  if (star?.[1]) {
    try {
      return decodeURIComponent(star[1].trim())
    } catch {
      /* fall through to the plain name */
    }
  }
  const plain = /filename\s*=\s*"?([^";]+)"?/i.exec(header)
  // never let the server pick a path: only the last segment is used
  const name = plain?.[1]?.trim().split(/[\\/]/).pop()
  return name || fallback
}

/** Saves a blob as a file and frees the temporary address right after. */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

/** With `responseType: 'blob'` an error body arrives as a Blob too: read the JSON message out of it. */
export async function blobErrorMessage(error: unknown): Promise<string> {
  if (isAxiosError(error) && error.response?.data instanceof Blob) {
    try {
      error.response.data = JSON.parse(await error.response.data.text())
    } catch {
      /* not JSON: use the generic message */
    }
  }
  return errorMessage(error)
}
