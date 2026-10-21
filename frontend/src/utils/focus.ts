import { nextTick } from 'vue'

/** After a failed submit, move the focus to the first field with an error so keyboard and screen-reader users land on it. */
export async function focusFirstError(errors: Record<string, string>): Promise<void> {
  const first = Object.keys(errors)[0]
  if (!first) return
  await nextTick()
  document.getElementById(first)?.focus()
}
