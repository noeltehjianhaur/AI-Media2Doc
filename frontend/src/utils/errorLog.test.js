import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { eventBus } from './eventBus'
import { clearErrorEntries, getErrorEntries, recordAppError } from './errorLog'

const STORAGE_KEY = 'aiMedia2DocErrorLog'
const values = new Map()

describe('error log', () => {
  beforeEach(() => {
    values.clear()
    vi.stubGlobal('localStorage', {
      getItem: key => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, String(value)),
      removeItem: key => values.delete(key)
    })
  })

  afterEach(() => {
    eventBus.off('error-log-updated')
    vi.unstubAllGlobals()
  })

  it('stores detailed errors and publishes the updated log', () => {
    const listener = vi.fn()
    eventBus.on('error-log-updated', listener)

    const entry = recordAppError(new Error('429 RESOURCE_EXHAUSTED'), {
      source: '/api/v1/audio/transcription-tasks',
      status: 429
    })

    expect(getErrorEntries()).toEqual([entry])
    expect(JSON.parse(values.get(STORAGE_KEY))).toEqual([entry])
    expect(listener).toHaveBeenCalledWith([entry])
  })

  it('clears saved errors and notifies the panel', () => {
    recordAppError('provider failed')
    const listener = vi.fn()
    eventBus.on('error-log-updated', listener)

    clearErrorEntries()

    expect(getErrorEntries()).toEqual([])
    expect(listener).toHaveBeenCalledWith([])
  })
})
