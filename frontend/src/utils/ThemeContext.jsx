import { createContext, useCallback, useContext, useEffect, useState } from 'react'

export const THEMES = [
  {
    id: 'classic',
    label: 'HomeDeco Classic',
    emoji: '🏠',
    vars: {
      '--tm-primary':       '#0058a3',
      '--tm-primary-light': '#00a8ff',
      '--tm-accent':        '#0058a3',
      '--tm-page-bg':       '#f5f5f5',
      '--tm-header-bg':     '#ffffff',
      '--tm-nav-stripe':    '#0058a3',
      '--tm-logo-from':     '#496f67',
      '--tm-logo-to':       '#31556d',
      '--tm-btn-text':      '#ffffff',
      '--tm-reco-badge-bg': 'linear-gradient(120deg,#ffe9d9,#ffd8bf 55%,#ffd0a8)',
      '--tm-reco-badge-fg': '#6b2a00',
      '--tm-price-color':   '#f04400',
    },
  },
  {
    id: 'football',
    label: 'Football World Cup',
    emoji: '⚽',
    vars: {
      '--tm-primary':       '#1a7340',
      '--tm-primary-light': '#ffd700',
      '--tm-accent':        '#2e8b4a',
      '--tm-page-bg':       '#f0f7f2',
      '--tm-header-bg':     '#ffffff',
      '--tm-nav-stripe':    '#1a7340',
      '--tm-logo-from':     '#1a5c2e',
      '--tm-logo-to':       '#2e8b4a',
      '--tm-btn-text':      '#ffffff',
      '--tm-reco-badge-bg': 'linear-gradient(120deg,#fffde0,#fff59d 55%,#ffd600)',
      '--tm-reco-badge-fg': '#5c4a00',
      '--tm-price-color':   '#1a7340',
    },
  },
  {
    id: 'night',
    label: 'Night Mode',
    emoji: '🌙',
    vars: {
      '--tm-primary':       '#7c3aed',
      '--tm-primary-light': '#a78bfa',
      '--tm-accent':        '#7c3aed',
      '--tm-page-bg':       '#0f0f1a',
      '--tm-header-bg':     '#1a1a2e',
      '--tm-nav-stripe':    '#7c3aed',
      '--tm-logo-from':     '#312060',
      '--tm-logo-to':       '#4c1d95',
      '--tm-btn-text':      '#ffffff',
      '--tm-reco-badge-bg': 'linear-gradient(120deg,#2d1b6e,#4c1d95)',
      '--tm-reco-badge-fg': '#c4b5fd',
      '--tm-price-color':   '#a78bfa',
    },
  },
  {
    id: 'ocean',
    label: 'Ocean Breeze',
    emoji: '🌊',
    vars: {
      '--tm-primary':       '#0077b6',
      '--tm-primary-light': '#00b4d8',
      '--tm-accent':        '#0096c7',
      '--tm-page-bg':       '#e8f4f8',
      '--tm-header-bg':     '#ffffff',
      '--tm-nav-stripe':    '#0077b6',
      '--tm-logo-from':     '#005f73',
      '--tm-logo-to':       '#0a9396',
      '--tm-btn-text':      '#ffffff',
      '--tm-reco-badge-bg': 'linear-gradient(120deg,#caf0f8,#90e0ef)',
      '--tm-reco-badge-fg': '#023e8a',
      '--tm-price-color':   '#0077b6',
    },
  },
  {
    id: 'cherry',
    label: 'Cherry Blossom',
    emoji: '🌸',
    vars: {
      '--tm-primary':       '#c2185b',
      '--tm-primary-light': '#f48fb1',
      '--tm-accent':        '#ad1457',
      '--tm-page-bg':       '#fdf0f5',
      '--tm-header-bg':     '#ffffff',
      '--tm-nav-stripe':    '#c2185b',
      '--tm-logo-from':     '#880e4f',
      '--tm-logo-to':       '#c2185b',
      '--tm-btn-text':      '#ffffff',
      '--tm-reco-badge-bg': 'linear-gradient(120deg,#fce4ec,#f8bbd0)',
      '--tm-reco-badge-fg': '#880e4f',
      '--tm-price-color':   '#c2185b',
    },
  },
  {
    id: 'festive',
    label: 'Festive Gold',
    emoji: '🎉',
    vars: {
      '--tm-primary':       '#b71c1c',
      '--tm-primary-light': '#ffd54f',
      '--tm-accent':        '#c62828',
      '--tm-page-bg':       '#fff8f0',
      '--tm-header-bg':     '#ffffff',
      '--tm-nav-stripe':    '#b71c1c',
      '--tm-logo-from':     '#7f0000',
      '--tm-logo-to':       '#b71c1c',
      '--tm-btn-text':      '#ffffff',
      '--tm-reco-badge-bg': 'linear-gradient(120deg,#fff9c4,#ffe082)',
      '--tm-reco-badge-fg': '#795548',
      '--tm-price-color':   '#b71c1c',
    },
  },
]

const STORAGE_KEY = 'hm010_theme'
const ThemeContext = createContext({ themeId: 'classic', setThemeId: () => {} })

function applyTheme(themeId) {
  const theme = THEMES.find((t) => t.id === themeId) || THEMES[0]
  const root = document.documentElement
  for (const [key, value] of Object.entries(theme.vars)) {
    root.style.setProperty(key, value)
  }
  root.setAttribute('data-theme', theme.id)
}

export function ThemeProvider({ children }) {
  const [themeId, setThemeIdState] = useState(() => {
    return localStorage.getItem(STORAGE_KEY) || 'classic'
  })

  useEffect(() => {
    applyTheme(themeId)
  }, [themeId])

  const setThemeId = useCallback((id) => {
    localStorage.setItem(STORAGE_KEY, id)
    setThemeIdState(id)
  }, [])

  return (
    <ThemeContext.Provider value={{ themeId, setThemeId }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  return useContext(ThemeContext)
}
