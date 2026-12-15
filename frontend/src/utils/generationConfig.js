export const DEFAULT_LANGUAGE_1 = 'English'
export const DEFAULT_LANGUAGE_2 = 'Simplified Chinese'

export function isSafeFolderName(value) {
  const name = value.trim()
  return !name || /^[A-Za-z0-9](?:[A-Za-z0-9_-]{0,62}[A-Za-z0-9])?$/.test(name)
}

export function buildGenerationPrompt(text, language1, language2) {
  return `Create one complete Markdown document from the source below.
Produce all five sections in ${language1} and again in ${language2}. Do not omit or merge either language.
Use this exact structure, keeping the English section headings so they can be rendered consistently:

# Document title
## ${language1}
### Study Notes
### Xiaohongshu
### WeChat Articles
### Summary
### Mindmap
## ${language2}
### Study Notes
### Xiaohongshu
### WeChat Articles
### Summary
### Mindmap

Write the content under each section in its respective language. Make the Study Notes detailed, Xiaohongshu engaging, WeChat Articles well structured, and Summary concise. Under each Mindmap heading, provide a single nested Markdown bullet list representing the root and branches; indent child bullets by two spaces. Do not use JSON, code fences, scripts or external resources for the mindmap.
Preserve important facts without inventing details. Where source timestamps are available, include relevant time ranges and optional screenshot markers on their own lines as #image[seconds], using integer seconds.
Return only the Markdown document.

<text_content>
${text}
</text_content>`
}
