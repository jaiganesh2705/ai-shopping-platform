import { useEffect, useMemo, useState } from 'react'
import { useLocation } from 'react-router-dom'

const DEFAULT_POPUP_URL = '/aem-api/bin/wknd/popup'
const GUEST_POPUP_PATH = '/content/experience-fragments/wknd/popup-guest-signup/master'
const LOGGED_IN_POPUP_PATH = '/content/experience-fragments/wknd/popup-offer/master'
const HIDDEN_ROUTES = new Set(['/login', '/register', '/reset-password'])

export default function AemPopupMessage({ isLoggedIn = false }) {
  const location = useLocation()
  const popupUrl = useMemo(() => import.meta.env.VITE_AEM_POPUP_URL || DEFAULT_POPUP_URL, [])

  const [loading, setLoading] = useState(true)
  const [config, setConfig] = useState(null)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    let cancelled = false
    const popupPath = isLoggedIn ? LOGGED_IN_POPUP_PATH : GUEST_POPUP_PATH

    if (HIDDEN_ROUTES.has(location.pathname)) {
      setLoading(false)
      setVisible(false)
      return () => {
        cancelled = true
      }
    }

    fetch(`${popupUrl}?path=${encodeURIComponent(popupPath)}`, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
      },
    })
      .then(async (response) => {
        const contentType = response.headers.get('content-type') || ''
        if (!response.ok) {
          throw new Error(`Popup request failed (${response.status})`)
        }
        if (!contentType.includes('application/json')) {
          throw new Error('Popup endpoint returned non-JSON response')
        }
        return response.json()
      })
      .then((data) => {
        if (cancelled || !data || !data.enabled) return

        const actionLabel = (data.signup?.label || '').trim() || (isLoggedIn ? 'Shop now' : 'Sign up')
        const actionUrl = (data.signup?.url || '').trim() || (isLoggedIn ? '/' : '/login')

        setConfig({
          id: data.id || 'wknd-popup-default',
          title: data.title || 'Special Offer',
          message: data.message || 'Explore our latest collection.',
          action: {
            label: actionLabel,
            url: actionUrl,
          },
          showEmailInput: !isLoggedIn,
          emailPlaceholder: data.signup?.emailPlaceholder || 'Enter your email address',
          dismiss: {
            label: data.dismiss?.label || 'Dismiss',
          },
        })
        setVisible(true)
      })
      .catch(() => {
        // Keep app functional even if AEM popup is not reachable.
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [popupUrl, isLoggedIn, location.pathname])

  const closePopup = () => {
    setVisible(false)
  }

  if (HIDDEN_ROUTES.has(location.pathname) || loading || !visible || !config) {
    return null
  }

  return (
    <div className="aem-popup-overlay" role="dialog" aria-modal="true" aria-label={config.title}>
      <div className="aem-popup-card">
        <h2 className="aem-popup-title">{config.title}</h2>
        <p className="aem-popup-message">{config.message}</p>

        {config.showEmailInput && (
          <div className="aem-popup-email">
            <input type="email" placeholder={config.emailPlaceholder} aria-label={config.emailPlaceholder} />
          </div>
        )}

        <div className="aem-popup-actions">
          <a
            className="aem-popup-btn aem-popup-btn-primary"
            href={config.action.url}
            onClick={closePopup}
          >
            {config.action.label}
          </a>
          <button type="button" className="aem-popup-btn aem-popup-btn-secondary" onClick={closePopup}>
            {config.dismiss.label}
          </button>
        </div>
      </div>
    </div>
  )
}
