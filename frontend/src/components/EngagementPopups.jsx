import { useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import './EngagementPopups.css'

const OFFER_DISMISS_MS = 9000
const CART_POPUP_DISMISS_MS = 8000
const CART_POPUP_INTERVAL_MS = 45000
const CART_POPUP_INITIAL_DELAY_MS = 12000

const ROUTES_WITHOUT_NUDGE = new Set(['/login', '/register', '/reset-password', '/cart', '/checkout'])

export default function EngagementPopups({ isLoggedIn, userEmail, cartItems = [] }) {
  const location = useLocation()
  const navigate = useNavigate()

  const [showOffer, setShowOffer] = useState(false)
  const [showCartNudge, setShowCartNudge] = useState(false)

  const cartCount = useMemo(
    () => cartItems.reduce((sum, item) => sum + Number(item.quantity || 0), 0),
    [cartItems],
  )

  const canShowCartNudge = cartCount > 0 && !ROUTES_WITHOUT_NUDGE.has(location.pathname)

  useEffect(() => {
    if (!isLoggedIn || !userEmail) {
      setShowOffer(false)
      return
    }

    const key = `welcome_offer_seen:${userEmail.toLowerCase()}`
    if (localStorage.getItem(key) === '1') return

    setShowOffer(true)
    localStorage.setItem(key, '1')

    const timer = window.setTimeout(() => {
      setShowOffer(false)
    }, OFFER_DISMISS_MS)

    return () => {
      window.clearTimeout(timer)
    }
  }, [isLoggedIn, userEmail])

  useEffect(() => {
    if (!canShowCartNudge || showOffer) {
      setShowCartNudge(false)
      return
    }

    const startTimer = window.setTimeout(() => {
      setShowCartNudge(true)
    }, CART_POPUP_INITIAL_DELAY_MS)

    const pulseTimer = window.setInterval(() => {
      setShowCartNudge(true)
    }, CART_POPUP_INTERVAL_MS)

    return () => {
      window.clearTimeout(startTimer)
      window.clearInterval(pulseTimer)
    }
  }, [canShowCartNudge, showOffer])

  useEffect(() => {
    if (!showCartNudge) return undefined

    const timer = window.setTimeout(() => {
      setShowCartNudge(false)
    }, CART_POPUP_DISMISS_MS)

    return () => {
      window.clearTimeout(timer)
    }
  }, [showCartNudge])

  const cartHighlight = cartItems[0]

  return (
    <>
      {showOffer && (
        <aside className="hm010-engagement-pop hm010-engagement-pop--offer" role="dialog" aria-label="Welcome offer">
          <button
            type="button"
            className="hm010-engagement-close"
            aria-label="Close welcome offer"
            onClick={() => setShowOffer(false)}
          >
            ×
          </button>
          <div className="hm010-engagement-badge">NEW</div>
          <h3>Welcome to HomeDeco</h3>
          <p className="hm010-engagement-highlight">30% OFF for your first order</p>
          <p className="hm010-engagement-sub">Use coupon code <strong>NEWP</strong> at checkout.</p>
          <div className="hm010-engagement-actions">
            <button type="button" onClick={() => setShowOffer(false)}>
              Continue
            </button>
            <button type="button" className="hm010-engagement-primary" onClick={() => navigate('/search?q=sofa')}>
              Shop now
            </button>
          </div>
        </aside>
      )}

      {showCartNudge && !showOffer && canShowCartNudge && (
        <aside className="hm010-engagement-pop hm010-engagement-pop--cart" role="dialog" aria-label="Cart reminder">
          <button
            type="button"
            className="hm010-engagement-close"
            aria-label="Close cart reminder"
            onClick={() => setShowCartNudge(false)}
          >
            ×
          </button>
          <div className="hm010-engagement-badge">CART</div>
          <h3>Your cart is calling</h3>
          <p className="hm010-engagement-sub">You have <strong>{cartCount}</strong> item{cartCount > 1 ? 's' : ''} waiting.</p>
          {cartHighlight?.name && (
            <p className="hm010-engagement-item">Pick up where you left off: {cartHighlight.name}</p>
          )}
          <div className="hm010-engagement-actions">
            <button type="button" onClick={() => setShowCartNudge(false)}>
              Later
            </button>
            <button type="button" className="hm010-engagement-primary" onClick={() => navigate('/cart')}>
              View cart
            </button>
          </div>
        </aside>
      )}
    </>
  )
}
