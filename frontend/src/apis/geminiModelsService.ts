import httpService from './http'
import type { APIResponse } from './types'

const STORAGE_KEY = 'selectedGeminiModel'
export const DEFAULT_GEMINI_MODEL = 'gemini-helium'

export interface GeminiModelOption {
  id: string
  name: string
  description: string
  preview?: boolean
}

export interface GeminiModelSettings {
  configured: boolean
  default_model: string
  models: GeminiModelOption[]
}

export const getStoredGeminiModel = (): string | null => {
  try {
    return localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

export const getSelectedGeminiModel = (): string =>
  getStoredGeminiModel() || DEFAULT_GEMINI_MODEL

export const setSelectedGeminiModel = (model: string): boolean => {
  try {
    localStorage.setItem(STORAGE_KEY, model)
    return true
  } catch {
    return false
  }
}

export const fetchGeminiModelSettings = async (): Promise<GeminiModelSettings> => {
  const response = await httpService.request<APIResponse<GeminiModelSettings>>({
    url: '/api/v1/llm/models',
    method: 'GET'
  })

  if (!response.success || !response.data) {
    throw new Error(response.error?.message || 'Failed to load Gemini models')
  }

  return response.data
}
