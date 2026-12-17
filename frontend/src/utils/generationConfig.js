export const DEFAULT_LANGUAGE_1 = 'English'
export const DEFAULT_LANGUAGE_2 = 'Simplified Chinese'

export const GENERATION_LANGUAGES = [
  { value: 'English', labelKey: 'settings.language.english' },
  { value: 'Simplified Chinese', labelKey: 'settings.language.chinese' },
  { value: 'Traditional Chinese', labelKey: 'settings.language.traditionalChinese' },
  { value: 'Malay', labelKey: 'settings.language.malay' },
  { value: 'Japanese', labelKey: 'settings.language.japanese' },
  { value: 'Korean', labelKey: 'settings.language.korean' },
  { value: 'Spanish', labelKey: 'settings.language.spanish' },
  { value: 'French', labelKey: 'settings.language.french' },
  { value: 'German', labelKey: 'settings.language.german' }
]

const languageDefaultsKey = 'generationLanguageDefaults'

export function getGenerationLanguageDefaults(storage) {
  const defaults = [DEFAULT_LANGUAGE_1, DEFAULT_LANGUAGE_2]
  try {
    const saved = JSON.parse((storage ?? globalThis.localStorage).getItem(languageDefaultsKey))
    if (Array.isArray(saved) && saved.length === 2 && saved[0] !== saved[1] &&
        saved.every(value => GENERATION_LANGUAGES.some(language => language.value === value))) {
      return saved
    }
  } catch (error) {
    console.warn('Could not read default document languages', error)
  }
  return defaults
}

export function setGenerationLanguageDefaults(languages, storage = globalThis.localStorage) {
  storage.setItem(languageDefaultsKey, JSON.stringify(languages))
}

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
