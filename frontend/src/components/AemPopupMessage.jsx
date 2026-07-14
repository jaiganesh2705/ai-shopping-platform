import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

const POPUP_API_URL = '/aem-api/bin/wknd/popup'

const hasValidAuthToken = (token) => {
  if (!token) return false
  const normalized = String(token).trim().toLowerCase()
  return normalized !== 'null' && normalized !== 'undefined'
}

export default function AemPopupMessage({ guestPopupFragmentPath, loggedInPopupFragmentPath }) {
  const location = useLocation()
  const [tokenSnapshot, setTokenSnapshot] = useState(() => localStorage.getItem('access_token'))

  useEffect(() => {
    const syncToken = () => {
      setTokenSnapshot(localStorage.getItem('access_token'))
    }

    syncToken()
    window.addEventListener('storage', syncToken)
    window.addEventListener('focus', syncToken)

    return () => {
      window.removeEventListener('storage', syncToken)
      window.removeEventListener('focus', syncToken)
    }
  }, [])

  const effectivePopupPath = hasValidAuthToken(tokenSnapshot)
    ? loggedInPopupFragmentPath
    : guestPopupFragmentPath

  const popupUrl = useMemo(() => {
    const baseUrl = import.meta.env.VITE_AEM_POPUP_URL || POPUP_API_URL
    if (!effectivePopupPath) return baseUrl

    const params = new URLSearchParams({ path: effectivePopupPath })
    return `${baseUrl}?${params.toString()}`
  }, [effectivePopupPath])

  const [loading, setLoading] = useState(true)
  const [config, setConfig] = useState(null)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setVisible(false)
    setConfig(null)

    fetch(popupUrl, {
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

        const popupId = data.id || 'wknd-popup-default'
        const isLoggedInPopup = hasValidAuthToken(tokenSnapshot)

        setConfig({
          id: popupId,
          title: isLoggedInPopup ? 'Welcome back, Member' : (data.title || 'Special Offer'),
          message: data.message || 'Explore our latest collection.',
          dismissAfterHours: Number.isFinite(data.dismissAfterHours) ? data.dismissAfterHours : 24,
          signup: {
            label: data.signup?.label || 'Sign up',
            url: data.signup?.url || '#',
            emailPlaceholder: data.signup?.emailPlaceholder || 'Enter your email address',
          },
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
  }, [popupUrl])

  const closePopup = () => {
    setVisible(false)
  }

  if (location.pathname !== '/' || loading || !visible || !config) {
    return null
  }

  const isLoggedIn = hasValidAuthToken(tokenSnapshot)

  return (
    <div className="aem-popup-overlay" role="dialog" aria-modal="true" aria-label={config.title}>
      <div className="aem-popup-card">
        <button
          type="button"
          className="aem-popup-close"
          onClick={closePopup}
          aria-label={config.dismiss.label}
        >
          ×
        </button>
        <h2 className="aem-popup-title">{config.title}</h2>
        <p className="aem-popup-message">{config.message}</p>

        <div className="aem-popup-actions">
          <Link
            className="aem-popup-btn aem-popup-btn-secondary"
            to="/search"
            onClick={closePopup}
          >
            Shop now
          </Link>
          {!isLoggedIn && (
            <Link
              className="aem-popup-btn aem-popup-btn-primary"
              to="/login"
              onClick={closePopup}
            >
              Sign up
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
