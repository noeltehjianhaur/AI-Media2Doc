import { describe, expect, it } from 'vitest'
import { getMindMapThemeOptions } from './mindMapTheme'

describe('getMindMapThemeOptions', () => {
  it('leaves the library defaults alone in light mode', () => {
    expect(getMindMapThemeOptions(false, '#232425')).toEqual({})
  })

  it('paints the requested background and dark nodes in dark mode', () => {
    const { themeConfig, expandBtnStyle } = getMindMapThemeOptions(true, '#232425')

    expect(themeConfig.backgroundColor).toBe('#232425')
    expect(themeConfig.second.fillColor).not.toBe('#fff')
    expect(expandBtnStyle.fill).not.toBe('#fff')
  })
})
