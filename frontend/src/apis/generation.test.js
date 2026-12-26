import { beforeEach, describe, expect, it, vi } from 'vitest'
import { formatTranscript, getGenerationLanguageDefaults, isSafeFolderName, setGenerationLanguageDefaults } from '../utils/generationConfig'

vi.mock('./http', () => ({ default: { request: vi.fn() } }))

import httpService from './http'
import { pollAsrTaskDetails } from './asrService'
import { submitLinkTask } from './linkService'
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

  it('generates from the submitted link task transcript and sends it with the document to the record API', async () => {
    const sourceUrl = 'https://www.rednote.com/discovery/item/fixture'
    const transcript = [{
      start_time: 1000, end_time: 3000, text: 'The copper telescope tracks Saturn.',
      visual_actions: ['Aim telescope']
    }]
    const document = '# Telescope demonstration\n\n### Summary\nThe copper telescope tracks Saturn.'
    httpService.request.mockResolvedValueOnce({ success: true, data: { task_id: 'asr-fixture' } })
      .mockResolvedValueOnce({ success: true, data: { status: 'finished', result: transcript } })
      .mockImplementationOnce(async ({ data }) => {
        expect(data.messages[0].content).toContain(
          '<text_content>\n[00:01 - 00:03 时间范围秒数:(1s-3s)] The copper telescope tracks Saturn.\n' +
          'Visual context: Aim telescope\n</text_content>'
        )
        return { success: true, data: { choices: [{ message: { content: document } }], model: 'test' } }
      })
      .mockResolvedValueOnce({ success: true, data: { output_path: 'x.html', files: {} } })

    const { task_id: taskId } = await submitLinkTask(sourceUrl, 'audio_video')
    const task = await pollAsrTaskDetails(taskId, 1)
    const generation = await generateMarkdownResult(formatTranscript(task.result), 'unified', '', 120, 8192)
    await createOutputRecord({
      processingMode: 'audio_video', transcript: task.result, generatedContent: generation.content,
      metadata: { source_type: 'link', source_url: sourceUrl }
    })

    const [submission, poll, , record] = httpService.request.mock.calls.map(([request]) => request)
    expect(submission.data.url).toBe(sourceUrl)
    expect(poll.url).toBe('/api/v1/audio/transcription-tasks/asr-fixture')
    expect(record.data).toMatchObject({
      transcript, generated_content: document, metadata: { source_url: sourceUrl }
    })
  })

  it.each([null, [], [{ start_time: 0, end_time: 3000, text: ' ' }]])(
    'does not call the generation provider for a transcript without source content (%j)',
    async transcript => {
      await expect(generateMarkdownResult(formatTranscript(transcript), 'unified', '', 120, 8192))
        .rejects.toThrow('No transcript content')
      expect(httpService.request).not.toHaveBeenCalled()
    }
  )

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
