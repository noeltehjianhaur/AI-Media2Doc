import { eventBus } from './eventBus'

const STORAGE_KEY = 'aiMedia2DocErrorLog'
const MAX_ENTRIES = 50
const DUPLICATE_WINDOW_MS = 2000

const readEntries = () => {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]')
    return Array.isArray(saved) ? saved : []
  } catch {
    return []
  }
}

export const getErrorEntries = () => readEntries()

export const recordAppError = (error, context = {}) => {
  const message = typeof error === 'string' ? error : error?.message
  if (!message?.trim()) return null

  const entries = readEntries()
  const latest = entries[0]
  const now = Date.now()
  if (
    latest?.message === message &&
    now - latest.timestamp < DUPLICATE_WINDOW_MS
  ) return latest

  const entry = {
    id: `${now}-${Math.random().toString(36).slice(2, 8)}`,
    timestamp: now,
    message: message.trim(),
    source: context.source || '',
    status: context.status || null
  }
  const nextEntries = [entry, ...entries].slice(0, MAX_ENTRIES)
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(nextEntries))
  } catch (storageError) {
    console.warn('Could not save the error log', storageError)
  }
  eventBus.emit('error-log-updated', nextEntries)
  return entry
}

export const clearErrorEntries = () => {
  try {
    localStorage.removeItem(STORAGE_KEY)
  } catch (error) {
    console.warn('Could not clear the error log', error)
  }
  eventBus.emit('error-log-updated', [])
}
