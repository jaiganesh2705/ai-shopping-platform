import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { getThemePreference, updateThemePreference } from '../services/api'

export const THEMES = [
  {
    id: 'classic',
    label: 'HomeDeco Classic',
    emoji: '🏠',
    vars: {
      '--tm-primary':              '#0058a3',
      '--tm-primary-light':        '#00a8ff',
      '--tm-page-bg':              '#f5f5f5',
      '--tm-header-bg':            '#ffffff',
      '--tm-header-shadow':        'none',
      '--tm-header-text':          '#111111',
      '--tm-header-icon-color':    '#222222',
      '--tm-nav-bar-bg':           'transparent',
      '--tm-nav-btn-color':        '#111111',
      '--tm-nav-stripe':           '#0058a3',
      '--tm-btn-text':             '#ffffff',
      '--tm-logo-from':            '#496f67',
      '--tm-logo-to':              '#31556d',
      '--tm-search-bg':            'linear-gradient(115deg,rgba(7,67,125,0.1),rgba(0,167,255,0.12))',
      '--tm-search-border':        'rgba(0,88,163,0.32)',
      '--tm-search-text':          '#15304a',
      '--tm-search-placeholder':   '#516f8a',
      '--tm-search-glow-focus':    '0 0 0 4px rgba(65,171,255,0.28),0 10px 24px rgba(0,88,163,0.22)',
      '--tm-section-title':        '#111111',
      '--tm-category-text':        '#111111',
      '--tm-category-subtext':     '#6b6b6b',
      '--tm-secondary-text':       '#464646',
      '--tm-reel-container-bg':    'linear-gradient(145deg,rgba(255,255,255,0.9),rgba(236,244,252,0.9))',
      '--tm-reel-container-border':'rgba(0,88,163,0.16)',
      '--tm-reel-btn-bg':          'radial-gradient(circle at 30% 30%,#ffffff,#ebf4ff 75%)',
      '--tm-reel-btn-border':      'rgba(0,88,163,0.18)',
      '--tm-reel-btn-color':       '#0f3e68',
      '--tm-reel-hover-border':    'rgba(0,88,163,0.5)',
      '--tm-reel-hover-color':     '#0058a3',
      '--tm-price-color':          '#f04400',
      '--tm-reco-badge-bg':        'linear-gradient(120deg,#ffe9d9,#ffd8bf 55%,#ffd0a8)',
      '--tm-reco-badge-fg':        '#6b2a00',
      '--tm-footer-bg':            '#f0f4fa',
      '--tm-footer-text':          '#111111',
    },
  },
  {
    id: 'football',
    label: 'Football World Cup',
    emoji: '⚽',
    vars: {
      '--tm-primary':              '#1a7340',
      '--tm-primary-light':        '#ffd700',
      '--tm-page-bg':              '#eef7f1',
      '--tm-header-bg':            'linear-gradient(180deg,#1e5c32 0%,#1a7340 100%)',
      '--tm-header-shadow':        '0 4px 20px rgba(26,115,64,0.4)',
      '--tm-header-text':          '#f0f7e8',
      '--tm-header-icon-color':    '#ffd700',
      '--tm-nav-bar-bg':           'linear-gradient(180deg,#2e8b4a 0%,#1a7340 100%)',
      '--tm-nav-btn-color':        '#e8f5e0',
      '--tm-nav-stripe':           '#2e8b4a',
      '--tm-btn-text':             '#ffffff',
      '--tm-logo-from':            '#1a5c2e',
      '--tm-logo-to':              '#2e8b4a',
      '--tm-search-bg':            'rgba(255,255,255,0.18)',
      '--tm-search-border':        'rgba(255,215,0,0.65)',
      '--tm-search-text':          '#f0f7e8',
      '--tm-search-placeholder':   'rgba(224,244,210,0.7)',
      '--tm-search-glow-focus':    '0 0 0 4px rgba(255,215,0,0.35),0 10px 24px rgba(26,115,64,0.4)',
      '--tm-section-title':        '#1a5c2e',
      '--tm-category-text':        '#1a5c2e',
      '--tm-category-subtext':     '#2e8b4a',
      '--tm-secondary-text':       '#2e6b42',
      '--tm-reel-container-bg':    'linear-gradient(145deg,rgba(224,242,228,0.95),rgba(192,228,200,0.9))',
      '--tm-reel-container-border':'rgba(26,115,64,0.28)',
      '--tm-reel-btn-bg':          'radial-gradient(circle at 30% 30%,#ffffff,#e8f5ec 75%)',
      '--tm-reel-btn-border':      'rgba(26,115,64,0.22)',
      '--tm-reel-btn-color':       '#1a5c2e',
      '--tm-reel-hover-border':    'rgba(26,115,64,0.6)',
      '--tm-reel-hover-color':     '#ffd700',
      '--tm-price-color':          '#1a7340',
      '--tm-reco-badge-bg':        'linear-gradient(120deg,#fffde0,#fff59d 55%,#ffd600)',
      '--tm-reco-badge-fg':        '#5c4a00',
      '--tm-footer-bg':            '#d4edd8',
      '--tm-footer-text':          '#1a3d23',
    },
  },
  {
    id: 'night',
    label: 'Night Mode',
    emoji: '🌙',
    vars: {
      '--tm-primary':              '#7c3aed',
      '--tm-primary-light':        '#a78bfa',
      '--tm-page-bg':              '#0f0f1a',
      '--tm-header-bg':            'linear-gradient(180deg,#1a1a2e 0%,#0d0d1f 100%)',
      '--tm-header-shadow':        '0 4px 24px rgba(124,58,237,0.35)',
      '--tm-header-text':          '#e0d9f7',
      '--tm-header-icon-color':    '#a78bfa',
      '--tm-nav-bar-bg':           'linear-gradient(180deg,#2a1a4e 0%,#1e1040 100%)',
      '--tm-nav-btn-color':        '#c4b5fd',
      '--tm-nav-stripe':           '#4c1d95',
      '--tm-btn-text':             '#ffffff',
      '--tm-logo-from':            '#312060',
      '--tm-logo-to':              '#4c1d95',
      '--tm-search-bg':            'rgba(255,255,255,0.07)',
      '--tm-search-border':        'rgba(167,139,250,0.4)',
      '--tm-search-text':          '#e0d9f7',
      '--tm-search-placeholder':   'rgba(196,181,253,0.5)',
      '--tm-search-glow-focus':    '0 0 0 4px rgba(167,139,250,0.3),0 10px 24px rgba(124,58,237,0.35)',
      '--tm-section-title':        '#e0d9f7',
      '--tm-category-text':        '#d8d0f5',
      '--tm-category-subtext':     '#9c8fcc',
      '--tm-secondary-text':       '#9c8fcc',
      '--tm-reel-container-bg':    'linear-gradient(145deg,rgba(42,26,78,0.9),rgba(30,16,64,0.9))',
      '--tm-reel-container-border':'rgba(167,139,250,0.25)',
      '--tm-reel-btn-bg':          'radial-gradient(circle at 30% 30%,#2a1a4e,#1e1040 75%)',
      '--tm-reel-btn-border':      'rgba(167,139,250,0.28)',
      '--tm-reel-btn-color':       '#c4b5fd',
      '--tm-reel-hover-border':    'rgba(167,139,250,0.6)',
      '--tm-reel-hover-color':     '#a78bfa',
      '--tm-price-color':          '#a78bfa',
      '--tm-reco-badge-bg':        'linear-gradient(120deg,#2d1b6e,#4c1d95)',
      '--tm-reco-badge-fg':        '#c4b5fd',
      '--tm-footer-bg':            '#0a0a14',
      '--tm-footer-text':          '#c4b5fd',
    },
  },
  {
    id: 'ocean',
    label: 'Ocean Breeze',
    emoji: '🌊',
    vars: {
      '--tm-primary':              '#0077b6',
      '--tm-primary-light':        '#00b4d8',
      '--tm-page-bg':              '#e8f4f8',
      '--tm-header-bg':            'linear-gradient(180deg,#e0f4fc 0%,#c8ebf8 100%)',
      '--tm-header-shadow':        '0 4px 20px rgba(0,119,182,0.18)',
      '--tm-header-text':          '#023e8a',
      '--tm-header-icon-color':    '#0077b6',
      '--tm-nav-bar-bg':           'linear-gradient(180deg,#0077b6 0%,#005f92 100%)',
      '--tm-nav-btn-color':        '#caf0f8',
      '--tm-nav-stripe':           '#0077b6',
      '--tm-btn-text':             '#ffffff',
      '--tm-logo-from':            '#005f73',
      '--tm-logo-to':              '#0a9396',
      '--tm-search-bg':            'linear-gradient(115deg,rgba(0,119,182,0.08),rgba(0,180,216,0.1))',
      '--tm-search-border':        'rgba(0,119,182,0.3)',
      '--tm-search-text':          '#023e8a',
      '--tm-search-placeholder':   '#5a9fc0',
      '--tm-search-glow-focus':    '0 0 0 4px rgba(0,180,216,0.3),0 10px 24px rgba(0,119,182,0.2)',
      '--tm-section-title':        '#023e8a',
      '--tm-category-text':        '#03589e',
      '--tm-category-subtext':     '#0077b6',
      '--tm-secondary-text':       '#4a7f9b',
      '--tm-reel-container-bg':    'linear-gradient(145deg,rgba(202,240,248,0.95),rgba(144,224,239,0.8))',
      '--tm-reel-container-border':'rgba(0,119,182,0.22)',
      '--tm-reel-btn-bg':          'radial-gradient(circle at 30% 30%,#ffffff,#e0f5fb 75%)',
      '--tm-reel-btn-border':      'rgba(0,119,182,0.2)',
      '--tm-reel-btn-color':       '#023e8a',
      '--tm-reel-hover-border':    'rgba(0,119,182,0.55)',
      '--tm-reel-hover-color':     '#0077b6',
      '--tm-price-color':          '#0077b6',
      '--tm-reco-badge-bg':        'linear-gradient(120deg,#caf0f8,#90e0ef)',
      '--tm-reco-badge-fg':        '#023e8a',
      '--tm-footer-bg':            '#c8e9f5',
      '--tm-footer-text':          '#023e8a',
    },
  },
  {
    id: 'cherry',
    label: 'Cherry Blossom',
    emoji: '🌸',
    vars: {
      '--tm-primary':              '#c2185b',
      '--tm-primary-light':        '#f48fb1',
      '--tm-page-bg':              '#fdf0f5',
      '--tm-header-bg':            'linear-gradient(180deg,#fff0f5 0%,#fce4ec 100%)',
      '--tm-header-shadow':        '0 4px 20px rgba(194,24,91,0.14)',
      '--tm-header-text':          '#880e4f',
      '--tm-header-icon-color':    '#c2185b',
      '--tm-nav-bar-bg':           'linear-gradient(180deg,#c2185b 0%,#ad1457 100%)',
      '--tm-nav-btn-color':        '#fce4ec',
      '--tm-nav-stripe':           '#c2185b',
      '--tm-btn-text':             '#ffffff',
      '--tm-logo-from':            '#880e4f',
      '--tm-logo-to':              '#c2185b',
      '--tm-search-bg':            'linear-gradient(115deg,rgba(194,24,91,0.06),rgba(244,143,177,0.1))',
      '--tm-search-border':        'rgba(194,24,91,0.28)',
      '--tm-search-text':          '#880e4f',
      '--tm-search-placeholder':   '#c06090',
      '--tm-search-glow-focus':    '0 0 0 4px rgba(244,143,177,0.35),0 10px 24px rgba(194,24,91,0.18)',
      '--tm-section-title':        '#880e4f',
      '--tm-category-text':        '#ad1457',
      '--tm-category-subtext':     '#c2185b',
      '--tm-secondary-text':       '#ad5070',
      '--tm-reel-container-bg':    'linear-gradient(145deg,rgba(252,228,236,0.95),rgba(248,187,208,0.85))',
      '--tm-reel-container-border':'rgba(194,24,91,0.2)',
      '--tm-reel-btn-bg':          'radial-gradient(circle at 30% 30%,#ffffff,#fce4ec 75%)',
      '--tm-reel-btn-border':      'rgba(194,24,91,0.16)',
      '--tm-reel-btn-color':       '#880e4f',
      '--tm-reel-hover-border':    'rgba(194,24,91,0.5)',
      '--tm-reel-hover-color':     '#c2185b',
      '--tm-price-color':          '#c2185b',
      '--tm-reco-badge-bg':        'linear-gradient(120deg,#fce4ec,#f8bbd0)',
      '--tm-reco-badge-fg':        '#880e4f',
      '--tm-footer-bg':            '#fce4ec',
      '--tm-footer-text':          '#880e4f',
    },
  },
  {
    id: 'festive',
    label: 'Festive Gold',
    emoji: '🎉',
    vars: {
      '--tm-primary':              '#b71c1c',
      '--tm-primary-light':        '#ffd54f',
      '--tm-page-bg':              '#fff8f0',
      '--tm-header-bg':            'linear-gradient(180deg,#c62828 0%,#b71c1c 100%)',
      '--tm-header-shadow':        '0 4px 22px rgba(183,28,28,0.45)',
      '--tm-header-text':          '#fff8e1',
      '--tm-header-icon-color':    '#ffd54f',
      '--tm-nav-bar-bg':           'linear-gradient(135deg,#b71c1c 0%,#7f0000 50%,#b71c1c 100%)',
      '--tm-nav-btn-color':        '#ffe082',
      '--tm-nav-stripe':           '#b71c1c',
      '--tm-btn-text':             '#ffffff',
      '--tm-logo-from':            '#7f0000',
      '--tm-logo-to':              '#b71c1c',
      '--tm-search-bg':            'rgba(255,255,255,0.2)',
      '--tm-search-border':        'rgba(255,213,79,0.7)',
      '--tm-search-text':          '#fff8e1',
      '--tm-search-placeholder':   'rgba(255,224,130,0.65)',
      '--tm-search-glow-focus':    '0 0 0 4px rgba(255,213,79,0.4),0 10px 24px rgba(183,28,28,0.4)',
      '--tm-section-title':        '#7f0000',
      '--tm-category-text':        '#b71c1c',
      '--tm-category-subtext':     '#c62828',
      '--tm-secondary-text':       '#9e4a4a',
      '--tm-reel-container-bg':    'linear-gradient(145deg,rgba(255,248,225,0.95),rgba(255,224,130,0.8))',
      '--tm-reel-container-border':'rgba(183,28,28,0.18)',
      '--tm-reel-btn-bg':          'radial-gradient(circle at 30% 30%,#ffffff,#fff8e1 75%)',
      '--tm-reel-btn-border':      'rgba(183,28,28,0.16)',
      '--tm-reel-btn-color':       '#7f0000',
      '--tm-reel-hover-border':    'rgba(183,28,28,0.5)',
      '--tm-reel-hover-color':     '#ffd54f',
      '--tm-price-color':          '#b71c1c',
      '--tm-reco-badge-bg':        'linear-gradient(120deg,#fff9c4,#ffe082)',
      '--tm-reco-badge-fg':        '#7f0000',
      '--tm-footer-bg':            '#fbe9e7',
      '--tm-footer-text':          '#7f0000',
    },
  },
]

const STORAGE_KEY = 'hm010_theme'
const AI_VARS_KEY = 'hm010_ai_vars'
const AI_NAME_KEY = 'hm010_ai_name'
const ThemeContext = createContext({ themeId: 'classic', setThemeId: () => {}, setCustomTheme: () => {}, aiThemeName: '' })

function applyTheme(themeId) {
  const root = document.documentElement

  if (themeId === 'ai_custom') {
    try {
      const stored = localStorage.getItem(AI_VARS_KEY)
      if (stored) {
        const vars = JSON.parse(stored)
        for (const [key, value] of Object.entries(vars)) {
          root.style.setProperty(key, value)
        }
        root.setAttribute('data-theme', 'ai_custom')
        return
      }
    } catch {}
    applyTheme('classic')
    return
  }

  const theme = THEMES.find((t) => t.id === themeId) || THEMES[0]
  for (const [key, value] of Object.entries(theme.vars)) {
    root.style.setProperty(key, value)
  }
  root.setAttribute('data-theme', theme.id)
}

export function ThemeProvider({ children }) {
  const [themeId, setThemeIdState] = useState(() => {
    return localStorage.getItem(STORAGE_KEY) || 'classic'
  })
  const [aiThemeName, setAiThemeNameState] = useState(() => {
    return localStorage.getItem(AI_NAME_KEY) || ''
  })
  const hasLocalThemeMutationRef = useRef(false)

  useEffect(() => {
    let mounted = true
    const token = localStorage.getItem('access_token')
    if (!token) return () => { mounted = false }

    getThemePreference()
      .then((res) => {
        if (!mounted) return
        // Do not overwrite user changes made DURING initial preference fetch.
        // If user changed theme while we were fetching, skip backend sync this round.
        if (hasLocalThemeMutationRef.current) {
          // Reset flag for next cycle (e.g. after page reload)
          hasLocalThemeMutationRef.current = false
          return
        }

        const payload = res.data || {}
        const nextThemeId = payload.theme_id || 'classic'
        const nextAiName = payload.ai_theme_name || ''
        const nextAiVars = payload.ai_theme_vars && typeof payload.ai_theme_vars === 'object'
          ? payload.ai_theme_vars
          : {}

        const backendHasMeaningfulPreference =
          nextThemeId === 'ai_custom'
            ? Object.keys(nextAiVars).length > 0
            : Boolean(payload.theme_id)

        // If backend has no real preference stored yet (e.g. new user, missing
        // user_preferences row, or server returned default classic+empty),
        // keep whatever the user already has in localStorage.
        if (!backendHasMeaningfulPreference) return

        // Preserve locally-applied AI custom theme when backend still says classic.
        const localThemeId = localStorage.getItem(STORAGE_KEY)
        if (localThemeId === 'ai_custom' && nextThemeId !== 'ai_custom') return

        localStorage.setItem(STORAGE_KEY, nextThemeId)
        localStorage.setItem(AI_NAME_KEY, nextAiName)
        localStorage.setItem(AI_VARS_KEY, JSON.stringify(nextAiVars))

        setAiThemeNameState(nextAiName)
        setThemeIdState(nextThemeId)
      })
      .catch(() => {
        // Keep local theme when backend preference is unavailable.
        hasLocalThemeMutationRef.current = false
      })

    return () => { mounted = false }
  }, [])

  useEffect(() => {
    applyTheme(themeId)
  }, [themeId])

  const setThemeId = useCallback((id) => {
    hasLocalThemeMutationRef.current = true
    localStorage.setItem(STORAGE_KEY, id)
    setThemeIdState(id)

    if (id !== 'ai_custom') {
      localStorage.setItem(AI_NAME_KEY, '')
      setAiThemeNameState('')
      updateThemePreference({ themeId: id, aiThemeName: '', aiThemeVars: {} })
        .then(() => {
          hasLocalThemeMutationRef.current = false
        })
        .catch(() => {
          hasLocalThemeMutationRef.current = false
        })
      return
    }

    const aiThemeVars = (() => {
      try {
        return JSON.parse(localStorage.getItem(AI_VARS_KEY) || '{}')
      } catch {
        return {}
      }
    })()
    updateThemePreference({ themeId: id, aiThemeName, aiThemeVars })
      .then(() => {
        hasLocalThemeMutationRef.current = false
      })
      .catch(() => {
        hasLocalThemeMutationRef.current = false
      })
  }, [aiThemeName])

  const setCustomTheme = useCallback((vars, name) => {
    try {
      hasLocalThemeMutationRef.current = true
      localStorage.setItem(AI_VARS_KEY, JSON.stringify(vars))
      localStorage.setItem(AI_NAME_KEY, name || '')
      localStorage.setItem(STORAGE_KEY, 'ai_custom')
      setAiThemeNameState(name || '')
      setThemeIdState('ai_custom')
      const root = document.documentElement
      for (const [key, value] of Object.entries(vars)) {
        root.style.setProperty(key, value)
      }
      root.setAttribute('data-theme', 'ai_custom')
      updateThemePreference({ themeId: 'ai_custom', aiThemeName: name || '', aiThemeVars: vars || {} })
        .then(() => {
          hasLocalThemeMutationRef.current = false
        })
        .catch(() => {
          hasLocalThemeMutationRef.current = false
        })
    } catch {}
  }, [])

  return (
    <ThemeContext.Provider value={{ themeId, setThemeId, setCustomTheme, aiThemeName }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  return useContext(ThemeContext)
}
