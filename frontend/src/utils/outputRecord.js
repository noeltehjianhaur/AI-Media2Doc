export const isHtmlRecord = (format, content) =>
    format === 'html' || /^\s*<!doctype html/i.test(content || '')

export const outputDownloadName = (outputPath, taskId, format) => {
    const pathName = String(outputPath || '').split('/').filter(Boolean).pop()
    if (pathName) return pathName
    return `record_${taskId}.${format === 'html' ? 'html' : 'md'}`
}

export const applyPublicationResult = (task, result) => {
    const { output_path, files, manifest, ...publication } = result
    task.publication = publication
    if (output_path && files) {
        task.outputPath = output_path
        task.outputFiles = files
        task.outputContent = files[output_path] || ''
    }
    if (manifest) task.outputManifest = manifest
}

export const canPublishOutputRecord = (task) =>
    !!task && task.publication?.status !== 'published' && Object.keys(task.outputFiles || {}).length > 0

export const outputRecordTitle = (task) =>
    task?.outputManifest?.title || task?.fileName || task?.outputPath || 'Untitled record'

export const standaloneHtmlDownload = (files, outputPath, outputContent, taskId) => {
    const entries = Object.entries(files || {})
    if (entries.length > 1) return null
    const [path, content] = entries[0] || []
    return {
        filename: outputDownloadName(outputPath || path, taskId, 'html'),
        content: typeof content === 'string' ? content : outputContent || ''
    }
}

export const prepareHtmlPreview = (html, outputPath, outputFiles) => {
    let preview = html || ''
    const outputDirectory = String(outputPath || '').split('/').slice(0, -1).join('/')
    if (!outputDirectory) return preview

    for (const [path, value] of Object.entries(outputFiles || {})) {
        if (!path.startsWith(`${outputDirectory}/`)) continue
        const relativePath = path.slice(outputDirectory.length + 1)
        if (typeof value === 'object' && value.encoding === 'base64') {
            const extension = path.toLowerCase().endsWith('.png') ? 'png' : 'jpeg'
            preview = preview.replaceAll(
                `src="${relativePath}"`,
                `src="data:image/${extension};base64,${value.content}"`
            )
        } else if (path.toLowerCase().endsWith('.svg')) {
            const dataUri = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(String(value))}`
            preview = preview.replaceAll(`src="${relativePath}"`, `src="${dataUri}"`)
        }
    }
    return preview
}

// The record is a separate document, so it cannot read the app's --m2d-* variables; these mirror them.
const DARK_PREVIEW_STYLE = '<style>'
    + 'html{color-scheme:dark}'
    + 'body{background:#1d1e1f;color:#e6e8eb}'
    + 'time{color:#8b929c}'
    + 'svg text{fill:#e6e8eb}'
    + 'svg rect{fill:#2a2b2d;stroke:#8b929c}'
    + 'svg line,svg path{stroke:#8b929c}'
    + 'img{background:#fff}'
    + '</style>'

// Placed after the record's own <style> so equal-specificity rules lose to it. Download output never goes through this.
export const withDarkPreviewStyle = (html) => {
    const head = /<\/head>/i.exec(html)
    if (!head) return html + DARK_PREVIEW_STYLE
    return html.slice(0, head.index) + DARK_PREVIEW_STYLE + html.slice(head.index)
}
