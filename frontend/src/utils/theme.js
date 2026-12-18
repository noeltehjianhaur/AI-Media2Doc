import { ref } from 'vue'

export const THEME_STORAGE_KEY = 'displayTheme'

const DARK_QUERY = '(prefers-color-scheme: dark)'
const defaultMatchMedia = (query) => globalThis.matchMedia?.(query)

// Shared by the settings switch, the sidebar toggle and the mind maps.
export const isDark = ref(false)

const isTheme = (value) => value === 'light' || value === 'dark'

export function getStoredTheme(storage = globalThis.localStorage) {
  try {
    const value = storage?.getItem(THEME_STORAGE_KEY)
    return isTheme(value) ? value : null
  } catch {
    return null
  }
}

export function getSystemTheme(matchMedia = defaultMatchMedia) {
  try {
    return matchMedia(DARK_QUERY)?.matches ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

// A saved choice wins; otherwise follow the operating system.
export function resolveTheme({ storage, matchMedia } = {}) {
  return getStoredTheme(storage) ?? getSystemTheme(matchMedia)
}

export function applyTheme(theme, root = globalThis.document?.documentElement) {
  const dark = theme === 'dark'
  isDark.value = dark
  root?.classList.toggle('dark', dark)
}

export function setTheme(theme, { storage = globalThis.localStorage, root } = {}) {
  if (!isTheme(theme)) return
  applyTheme(theme, root)
  try {
    storage?.setItem(THEME_STORAGE_KEY, theme)
  } catch {
    // Storage can be unavailable (private mode); the theme still applies for this session.
  }
}

export function toggleTheme(options) {
  setTheme(isDark.value ? 'light' : 'dark', options)
}

// The inline script in index.html applies the same rule before first paint.
export function initTheme({ storage, matchMedia = defaultMatchMedia, root } = {}) {
  applyTheme(resolveTheme({ storage, matchMedia }), root)
  try {
    matchMedia(DARK_QUERY)?.addEventListener?.('change', (event) => {
      if (!getStoredTheme(storage)) applyTheme(event.matches ? 'dark' : 'light', root)
    })
  } catch {
    // matchMedia is unavailable; the saved or default theme stays in place.
  }
}
