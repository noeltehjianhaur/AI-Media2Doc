const ACCENT = '#6fb3a4'
const NODE_FILL = '#2f3032'

// simple-mind-map paints its own backgrounds, so the dark palette is passed as constructor options.
// Light mode returns nothing and keeps the library defaults.
export function getMindMapThemeOptions(dark, backgroundColor) {
  if (!dark) return {}
  const box = { fillColor: NODE_FILL, color: '#e6e8eb', borderColor: ACCENT }
  return {
    themeConfig: {
      backgroundColor,
      lineColor: ACCENT,
      generalizationLineColor: ACCENT,
      associativeLineColor: '#cdd1d8',
      associativeLineTextColor: '#cdd1d8',
      second: { ...box },
      generalization: { ...box },
      node: { color: '#c4c9d0' }
    },
    expandBtnStyle: { color: '#cdd1d8', fill: NODE_FILL, fontSize: 13, strokeColor: '#8b929c' }
  }
}
