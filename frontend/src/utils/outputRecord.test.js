import { describe, expect, it } from 'vitest'
import { applyPublicationResult, isHtmlRecord, outputDownloadName, prepareHtmlPreview, standaloneHtmlDownload } from './outputRecord'

describe('output record helpers', () => {
    it('detects explicit HTML records', () => {
        expect(isHtmlRecord('html', '<h1>Record</h1>')).toBe(true)
        expect(isHtmlRecord('markdown', '# Record')).toBe(false)
    })

    it('uses the content-derived output filename', () => {
        expect(outputDownloadName('records/audio/2026/09/useful-title_20260916-010203.md', 4, 'markdown'))
            .toBe('useful-title_20260916-010203.md')
    })

    it('inlines the packaged SVG diagram in the standalone preview', () => {
        const preview = prepareHtmlPreview(
            '<img src="diagram.svg" alt="Process flowchart">',
            'records/audio-video/2026/09/demo/index.html',
            { 'records/audio-video/2026/09/demo/diagram.svg': '<svg><text>Flow</text></svg>' }
        )

        expect(preview).toContain('src="data:image/svg+xml;charset=utf-8,')
        expect(preview).not.toContain('src="diagram.svg"')
    })

    it('updates the stored path and HTML after a publication collision', () => {
        const task = { outputPath: 'old/index.html', outputContent: 'old', publication: { status: 'failed' } }
        applyPublicationResult(task, {
            status: 'published', commit_sha: 'abc', output_path: 'new/index.html',
            files: { 'new/index.html': 'new' }, manifest: { output_path: 'new/index.html' }
        })
        expect(task.outputPath).toBe('new/index.html')
        expect(task.outputContent).toBe('new')
        expect(task.outputManifest.output_path).toBe('new/index.html')
        expect(task.publication).toEqual({ status: 'published', commit_sha: 'abc' })
    })

    it('downloads one HTML document directly while keeping multi-file records zipped', () => {
        expect(standaloneHtmlDownload({ 'folder/index.html': '<html>one</html>' }, 'folder/index.html', '', 1))
            .toEqual({ filename: 'index.html', content: '<html>one</html>' })
        expect(standaloneHtmlDownload({}, '', '<html>legacy</html>', 1))
            .toEqual({ filename: 'record_1.html', content: '<html>legacy</html>' })
        expect(standaloneHtmlDownload({ 'index.html': '<html/>', 'image.png': 'image' }, 'index.html', '', 1))
            .toBeNull()
    })
})