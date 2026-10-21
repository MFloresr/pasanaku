/** Stands in for the plugin's `virtual:pwa-register` module in unit tests (the plugin is not loaded there). */
export function registerSW(): (reloadPage?: boolean) => Promise<void> {
  return async () => {}
}
