import { beforeEach, describe, expect, it, vi } from 'vitest'

const mocks = vi.hoisted(() => ({ openDB: vi.fn(), getAllFromIndex: vi.fn() }))
vi.mock('idb', () => ({ openDB: mocks.openDB, deleteDB: vi.fn() }))

describe('reusable transcriptions', () => {
  beforeEach(() => {
    vi.resetModules()
    vi.clearAllMocks()
    mocks.openDB.mockResolvedValue({ getAllFromIndex: mocks.getAllFromIndex })
  })

  it('uses the latest original transcript for the same mode, never a legacy translated transcript', async () => {
    mocks.getAllFromIndex.mockResolvedValue([
      { transcriptionText: 'legacy translation', processingMode: 'audio' },
      { originalTranscription: 'audio original', processingMode: 'audio' },
      { originalTranscription: 'video original', processingMode: 'audio_video' },
      { originalTranscription: 'new audio original', processingMode: 'audio' }
    ])
    const { getReusableTranscription } = await import('./db')
    expect((await getReusableTranscription('hash', 'audio')).originalTranscription).toBe('new audio original')
    expect((await getReusableTranscription('hash', 'audio_video')).originalTranscription).toBe('video original')
    mocks.getAllFromIndex.mockResolvedValue([{ transcriptionText: 'legacy translation', processingMode: 'audio' }])
    expect(await getReusableTranscription('hash', 'audio')).toBeNull()
  })

  it('migrates the unique output index so different configurations can be saved', async () => {
    const { initDB } = await import('./db')
    await initDB()
    const [name, version, options] = mocks.openDB.mock.calls[0]
    expect(name).toBe('videoTasksDB')
    expect(version).toBe(3)
    const store = { deleteIndex: vi.fn(), createIndex: vi.fn() }
    await options.upgrade({}, 2, 3, { objectStore: () => store })
    expect(store.deleteIndex).toHaveBeenCalledWith('md5_style_mode')
    expect(store.createIndex).toHaveBeenCalledWith('md5_style_mode', ['md5', 'contentStyle', 'processingMode'], { unique: false })
  })
})
