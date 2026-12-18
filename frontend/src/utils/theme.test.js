import { describe, expect, it } from 'vitest'
import { THEME_STORAGE_KEY, getStoredTheme, initTheme, isDark, resolveTheme, setTheme, toggleTheme } from './theme'

const createStorage = (initial = {}) => {
  const data = { ...initial }
  return {
    getItem: (key) => (key in data ? data[key] : null),
    setItem: (key, value) => { data[key] = String(value) }
  }
}

const createRoot = () => {
  const classes = new Set()
  return {
    classList: {
      toggle: (name, force) => { force ? classes.add(name) : classes.delete(name) },
      contains: (name) => classes.has(name)
    }
  }
}

const createMatchMedia = (matches) => {
  const listeners = []
  const query = { matches, addEventListener: (_, listener) => listeners.push(listener) }
  return {
    matchMedia: () => query,
    change: (next) => { query.matches = next; listeners.forEach((listener) => listener({ matches: next })) }
  }
}

describe('theme', () => {
  it('prefers the saved theme over the operating system setting', () => {
    const { matchMedia } = createMatchMedia(true)
    expect(resolveTheme({ storage: createStorage({ [THEME_STORAGE_KEY]: 'light' }), matchMedia })).toBe('light')
    expect(resolveTheme({ storage: createStorage({ [THEME_STORAGE_KEY]: 'dark' }), matchMedia: createMatchMedia(false).matchMedia })).toBe('dark')
  })

  it('falls back to the operating system when nothing valid is saved', () => {
    const { matchMedia } = createMatchMedia(true)
    const throwingStorage = { getItem: () => { throw new Error('blocked') } }
    expect(resolveTheme({ storage: createStorage(), matchMedia })).toBe('dark')
    expect(resolveTheme({ storage: createStorage({ [THEME_STORAGE_KEY]: 'blue' }), matchMedia })).toBe('dark')
    expect(getStoredTheme(throwingStorage)).toBeNull()
    expect(resolveTheme({ storage: throwingStorage, matchMedia: createMatchMedia(false).matchMedia })).toBe('light')
  })

  it('persists the choice, toggles the root class and updates the shared state', () => {
    const storage = createStorage()
    const root = createRoot()

    setTheme('dark', { storage, root })
    expect(root.classList.contains('dark')).toBe(true)
    expect(isDark.value).toBe(true)
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe('dark')

    toggleTheme({ storage, root })
    expect(root.classList.contains('dark')).toBe(false)
    expect(isDark.value).toBe(false)
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe('light')

    setTheme('sepia', { storage, root })
    expect(storage.getItem(THEME_STORAGE_KEY)).toBe('light')
  })

  it('keeps the theme for this session when storage is blocked', () => {
    const root = createRoot()
    setTheme('dark', { storage: { setItem: () => { throw new Error('blocked') } }, root })
    expect(root.classList.contains('dark')).toBe(true)
  })

  it('follows operating system changes only until a theme is chosen', () => {
    const storage = createStorage()
    const root = createRoot()
    const media = createMatchMedia(false)

    initTheme({ storage, root, matchMedia: media.matchMedia })
    expect(root.classList.contains('dark')).toBe(false)

    media.change(true)
    expect(root.classList.contains('dark')).toBe(true)

    setTheme('light', { storage, root })
    media.change(true)
    expect(root.classList.contains('dark')).toBe(false)
  })
})
