import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getGenerationLanguageDefaults, isSafeFolderName, setGenerationLanguageDefaults } from '../utils/generationConfig'

vi.mock('./http', () => ({ default: { request: vi.fn() } }))

import httpService from './http'
import { generateMarkdownResult } from './markdownService'
import { createOutputRecord } from './outputRecordService'

describe('unified generation', () => {
  beforeEach(() => vi.resetAllMocks())

  it('restores a saved document language pair independently of transcript translation', () => {
    const values = new Map([['targetLanguage', 'German']])
    const storage = {
      getItem: key => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, value)
    }

    expect(getGenerationLanguageDefaults(storage)).toEqual(['English', 'Simplified Chinese'])
    setGenerationLanguageDefaults(['French', 'Japanese'], storage)
    expect(getGenerationLanguageDefaults(storage)).toEqual(['French', 'Japanese'])
    expect(storage.getItem('targetLanguage')).toBe('German')
    setGenerationLanguageDefaults(['French', 'French'], storage)
    expect(getGenerationLanguageDefaults(storage)).toEqual(['English', 'Simplified Chinese'])
  })

  it('requests all sections in both languages without the legacy single-language override', async () => {
    httpService.request.mockResolvedValue({
      success: true,
      data: { choices: [{ message: { content: 'generated' } }], model: 'test', usage: null }
    })
    await generateMarkdownResult('source text', 'note', '', 120, 8192, 'French', 'Japanese')
    const data = httpService.request.mock.calls[0][0].data
    expect(data).not.toHaveProperty('target_language')
    const prompt = data.messages[0].content
    expect(prompt).toContain('## French')
    expect(prompt).toContain('## Japanese')
    for (const section of ['Study Notes', 'Xiaohongshu', 'WeChat Articles', 'Summary', 'Mindmap']) {
      expect(prompt.match(new RegExp(`### ${section}`, 'g'))).toHaveLength(2)
    }
    expect(prompt).toContain('nested Markdown bullet list')
    expect(prompt).toContain('source text')
  })

  it('passes the optional folder and metadata to the record endpoint', async () => {
    httpService.request.mockResolvedValue({ success: true, data: { output_path: 'x.html', files: {} } })
    const payload = {
      processingMode: 'audio', transcript: 'text', generatedContent: 'result',
      folderName: '  My-folder_1  ', metadata: { source_type: 'link', source_url: 'https://example.com', language_1: 'French', language_2: 'Japanese' }
    }
    await createOutputRecord(payload)
    expect(httpService.request.mock.calls[0][0].data).toMatchObject({
      folder_name: 'My-folder_1', metadata: payload.metadata
    })
    await createOutputRecord({ ...payload, folderName: '', metadata: { source_type: 'upload' } })
    const upload = httpService.request.mock.calls[1][0].data
    expect(upload.folder_name).toBeUndefined()
    expect(upload.metadata).not.toHaveProperty('source_url')
  })

  it('accepts only safe backend-compatible folder names or a blank value', () => {
    for (const name of ['', '  ', 'a', 'ABC_123-xy', 'a'.repeat(64)]) expect(isSafeFolderName(name)).toBe(true)
    for (const name of ['.', '..', '../path', 'a/b', 'a\\b', '_abc', 'abc-', 'a b', 'é', 'a'.repeat(65)]) {
      expect(isSafeFolderName(name)).toBe(false)
    }
  })
})
