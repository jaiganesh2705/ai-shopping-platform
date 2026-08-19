import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { claimSpinReward } from '../services/api'

const POPUP_API_URL = '/aem-api/bin/wknd/popup'
const MAX_SPINS_PER_USER = 3
const FALLBACK_WHEEL_OFFERS_EN = [
  { label: '10% OFF', code: 'SPIN10' },
  { label: '15% OFF', code: 'SPIN15' },
  { label: 'Free Shipping', code: 'SHIPFREE' },
  { label: '20% OFF', code: 'SPIN20' },
  { label: 'Bonus Points', code: 'BONUS500' },
  { label: 'Mystery Gift', code: 'GIFTBOX' },
]

const FALLBACK_COPY_EN = {
  memberTitle: 'Welcome back, Member',
  defaultTitle: 'Special Offer',
  defaultMessage: 'Explore our latest collection.',
  signupLabel: 'Sign up',
  dismissLabel: 'Dismiss',
  wheelTitle: 'Spin to Unlock Your Deal',
  spinAriaLabel: 'Spin the wheel',
  spinLabel: 'SPIN',
  spinningLabel: 'Spinning',
  wonPrefix: 'You won',
  codeLabel: 'Code',
  shopNowLabel: 'Shop now',
  signUpToClaimLabel: 'Sign up to claim',
}

const buildFallbackConfig = ({ isLoggedInUser, fallbackCopy, fallbackWheelOffers, popupPath }) => ({
  enabled: true,
  id: `wknd-popup-fallback:${popupPath || 'default'}`,
  title: isLoggedInUser ? fallbackCopy.memberTitle : fallbackCopy.defaultTitle,
  message: fallbackCopy.defaultMessage,
  dismissAfterHours: 24,
  copy: fallbackCopy,
  wheelOffers: fallbackWheelOffers,
  signup: {
    label: fallbackCopy.signupLabel,
    url: '#',
    emailPlaceholder: 'Enter your email address',
  },
  dismiss: {
    label: fallbackCopy.dismissLabel,
  },
})

const sanitizeWheelOffers = (offers) => {
  if (!Array.isArray(offers)) return []
  return offers
    .filter((offer) => offer && typeof offer.label === 'string' && typeof offer.code === 'string')
    .map((offer) => ({ label: offer.label, code: offer.code }))
}

const hasValidAuthToken = (token) => {
  if (!token) return false
  const normalized = String(token).trim().toLowerCase()
  return normalized !== 'null' && normalized !== 'undefined'
}

const getSpinStorageKey = (popupId, isLoggedIn) => `wknd-spin-count:${popupId}:${isLoggedIn ? 'signedin' : 'guest'}`
const buildSpinClaimKey = (popupId, spinNumber) => `${popupId}:spin:${spinNumber}`
export default function AemPopupMessage({ guestPopupFragmentPath, loggedInPopupFragmentPath }) {
  const location = useLocation()
  const navigate = useNavigate()
  const [tokenSnapshot, setTokenSnapshot] = useState(() => localStorage.getItem('access_token'))
  const query = useMemo(() => new URLSearchParams(location.search), [location.search])
  const popupUserOverride = query.get('popupUser')
  const isSignedInOverride = popupUserOverride === 'signedin'
  const isGuestOverride = popupUserOverride === 'guest'
  const isLoggedInUser = isSignedInOverride || (!isGuestOverride && hasValidAuthToken(tokenSnapshot))
  const fallbackCopy = FALLBACK_COPY_EN
  const fallbackWheelOffers = FALLBACK_WHEEL_OFFERS_EN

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

  const effectivePopupPath = isLoggedInUser
    ? loggedInPopupFragmentPath
    : guestPopupFragmentPath

  const popupUrl = useMemo(() => {
    // Static file overrides — used in GKE/GCP builds where no AEM Publish is available.
    const staticGuestUrl = import.meta.env.VITE_GUEST_POPUP_URL
    const staticMemberUrl = import.meta.env.VITE_MEMBER_POPUP_URL
    if (staticGuestUrl && !isLoggedInUser) return staticGuestUrl
    if (staticMemberUrl && isLoggedInUser) return staticMemberUrl

    const baseUrl = import.meta.env.VITE_AEM_POPUP_URL || POPUP_API_URL
    if (!effectivePopupPath) return baseUrl

    const params = new URLSearchParams({ path: effectivePopupPath })
    return `${baseUrl}?${params.toString()}`
  }, [effectivePopupPath, isLoggedInUser])

  const [loading, setLoading] = useState(true)
  const [config, setConfig] = useState(null)
  const [visible, setVisible] = useState(false)
  const [isSpinning, setIsSpinning] = useState(false)
  const [spinRotation, setSpinRotation] = useState(0)
  const [selectedOffer, setSelectedOffer] = useState(null)
  const [spinCount, setSpinCount] = useState(0)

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
        const isLoggedInPopup = isLoggedInUser
        const resolvedCopy = {
          ...fallbackCopy,
          ...(data.copy || {}),
        }
        const resolvedOffers = sanitizeWheelOffers(data.wheelOffers)

        setConfig({
          id: popupId,
          title: isLoggedInPopup ? resolvedCopy.memberTitle : (data.title || resolvedCopy.defaultTitle),
          message: data.message || resolvedCopy.defaultMessage,
          dismissAfterHours: Number.isFinite(data.dismissAfterHours) ? data.dismissAfterHours : 24,
          copy: resolvedCopy,
          wheelOffers: resolvedOffers.length > 0 ? resolvedOffers : fallbackWheelOffers,
          signup: {
            label: data.signup?.label || resolvedCopy.signupLabel,
            url: data.signup?.url || '#',
            emailPlaceholder: data.signup?.emailPlaceholder || 'Enter your email address',
          },
          dismiss: {
            label: data.dismiss?.label || resolvedCopy.dismissLabel,
          },
        })
        setSelectedOffer(null)
        setIsSpinning(false)
        setSpinRotation(0)
        const storageKey = getSpinStorageKey(popupId, isLoggedInPopup)
        const storedCount = Number.parseInt(localStorage.getItem(storageKey) || '0', 10)
        setSpinCount(Number.isFinite(storedCount) ? Math.max(0, storedCount) : 0)
        setVisible(true)
      })
      .catch((error) => {
        if (cancelled) return

        // Keep app functional even if AEM popup is not reachable.
        const fallbackConfig = buildFallbackConfig({
          isLoggedInUser,
          fallbackCopy,
          fallbackWheelOffers,
          popupPath: effectivePopupPath,
        })
        setConfig(fallbackConfig)
        setSelectedOffer(null)
        setIsSpinning(false)
        setSpinRotation(0)
        const storageKey = getSpinStorageKey(fallbackConfig.id, isLoggedInUser)
        const storedCount = Number.parseInt(localStorage.getItem(storageKey) || '0', 10)
        setSpinCount(Number.isFinite(storedCount) ? Math.max(0, storedCount) : 0)
        setVisible(fallbackConfig.enabled !== false)

        if (import.meta.env.DEV) {
          console.warn('AEM popup request failed, using fallback popup config.', error)
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [popupUrl, tokenSnapshot, fallbackCopy, fallbackWheelOffers, isLoggedInUser, location.pathname])

  const closePopup = () => {
    setVisible(false)
  }

  const handleSpin = () => {
    if (isSpinning || spinCount >= MAX_SPINS_PER_USER) return

    const activeOffers = config?.wheelOffers || []
    if (activeOffers.length === 0) return

    const randomIndex = Math.floor(Math.random() * activeOffers.length)
    const slice = 360 / activeOffers.length
    const targetOffset = (360 - (randomIndex * slice + slice / 2)) % 360
    // Keep total spin <= 3 turns by using at most 2 full turns plus correction.
    const extraTurns = 2 * 360

    setIsSpinning(true)
    setSelectedOffer(null)
    setSpinRotation((prev) => {
      const currentOffset = ((prev % 360) + 360) % 360
      const correction = ((targetOffset - currentOffset) + 360) % 360
      return prev + extraTurns + correction
    })

    const popupId = config?.id || 'wknd-popup-default'
    const nextCount = Math.min(spinCount + 1, MAX_SPINS_PER_USER)
    const claimPromise = claimSpinReward({
      campaignId: popupId,
      sessionId: sessionStorage.getItem('search_session_id') || undefined,
      idempotencyKey: buildSpinClaimKey(popupId, nextCount),
    })
      .then((res) => res?.data || null)
      .catch(() => null)

    window.setTimeout(async () => {
      const claimResult = await claimPromise

      if (claimResult?.outcome_type === 'COUPON' && claimResult?.coupon_code) {
        setSelectedOffer({ label: 'Coupon Reward', code: claimResult.coupon_code })
        sessionStorage.setItem('wknd-spin-won-code', claimResult.coupon_code)
        // Notify other pages (checkout) to refresh coupon wallet
        window.dispatchEvent(new CustomEvent('loyalty:reward-earned', { detail: { type: 'COUPON', code: claimResult.coupon_code } }))
      } else if (claimResult?.outcome_type === 'POINTS' && Number.isFinite(claimResult?.points)) {
        setSelectedOffer({ label: `${claimResult.points} Points`, code: 'POINTS' })
        // Notify other pages to refresh loyalty balance
        window.dispatchEvent(new CustomEvent('loyalty:reward-earned', { detail: { type: 'POINTS', points: claimResult.points } }))
      } else if (claimResult?.outcome_type === 'NONE') {
        setSelectedOffer({ label: 'No reward', code: 'NO_WIN' })
      } else {
        const fallbackOffer = activeOffers[randomIndex]
        setSelectedOffer(fallbackOffer)
        if (fallbackOffer?.code) {
          sessionStorage.setItem('wknd-spin-won-code', fallbackOffer.code)
          window.dispatchEvent(new CustomEvent('loyalty:reward-earned', { detail: { type: 'COUPON', code: fallbackOffer.code } }))
        }
      }

      setIsSpinning(false)

      setSpinCount(nextCount)
      localStorage.setItem(getSpinStorageKey(popupId, isLoggedIn), String(nextCount))

      if (isLoggedIn && nextCount >= MAX_SPINS_PER_USER) {
        setVisible(false)
        navigate('/search')
      }
    }, 4200)
  }

  if (location.pathname !== '/' || loading || !visible || !config) {
    return null
  }

  const isLoggedIn = isLoggedInUser
  const copy = config.copy || fallbackCopy
  const wheelOffers = config.wheelOffers || fallbackWheelOffers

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
        <h2 className="aem-popup-title">{copy.wheelTitle}</h2>
        {!isLoggedIn && config.message?.trim() && <p className="aem-popup-message">{config.message}</p>}

        <div className="aem-wheel-stage">
          <div className="aem-wheel-wrap" aria-hidden="true">
            <div className="aem-wheel-pointer" />
            <div
              className="aem-wheel"
              style={{ transform: `rotate(${spinRotation}deg)` }}
            >
              {wheelOffers.map((offer, index) => (
                <span
                  key={offer.code}
                  className="aem-wheel-label"
                  style={{ '--wheel-label-angle': `${(index * (360 / wheelOffers.length)) + ((360 / wheelOffers.length) / 2) - 90}deg` }}
                >
                  {offer.label}
                </span>
              ))}
            </div>
            <button
              type="button"
              className="aem-wheel-center-btn"
              onClick={handleSpin}
              disabled={isSpinning || spinCount >= MAX_SPINS_PER_USER}
              aria-label={copy.spinAriaLabel}
            >
              {isSpinning ? copy.spinningLabel : copy.spinLabel}
            </button>
          </div>
        </div>

        <div className="aem-popup-spin-actions">
          {spinCount >= MAX_SPINS_PER_USER && !isLoggedIn && (
            <p className="aem-popup-post-spin-status">Spin limit reached. Sign in to claim your offer.</p>
          )}
          {spinCount >= MAX_SPINS_PER_USER && isLoggedIn && (
            <p className="aem-popup-post-spin-status">Spin limit reached for this offer.</p>
          )}
          {selectedOffer && selectedOffer.code !== 'NO_WIN' && (
            <>
              <p className="aem-popup-win">
                {copy.wonPrefix} <strong>{selectedOffer.label}</strong>. {copy.codeLabel}: <strong>{selectedOffer.code}</strong>
              </p>
              {selectedOffer.code !== 'POINTS' && (
                <p className="aem-popup-post-spin-status">Use code {selectedOffer.code} at checkout.</p>
              )}
              {selectedOffer.code === 'POINTS' && (
                <p className="aem-popup-post-spin-status">Bonus points were credited to your loyalty wallet.</p>
              )}
            </>
          )}
          {selectedOffer && selectedOffer.code === 'NO_WIN' && (
            <p className="aem-popup-post-spin-status">No reward on this spin. Try again.</p>
          )}
        </div>

        <div className="aem-popup-actions">
          <Link
            className="aem-popup-btn aem-popup-btn-secondary"
            to="/"
            onClick={closePopup}
          >
            {copy.shopNowLabel}
          </Link>
          {!isLoggedIn && (
            <Link
              className="aem-popup-btn aem-popup-btn-primary"
              to="/login"
              onClick={closePopup}
            >
              {copy.signUpToClaimLabel}
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
