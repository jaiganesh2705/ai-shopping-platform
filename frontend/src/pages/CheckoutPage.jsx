import './CheckoutPage.css'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLocation } from 'react-router-dom'
import { getCheckout, getCheckoutQuote, getMyCoupons, placeOrder, getCart } from '../services/api'
import { inlineProductFallback } from '../utils/productHelpers'
import { SCRATCH_POINTS_STORAGE_KEY } from '../components/AemCartScratchBanner'
import Login from '../components/Login'
import Register from '../components/Register'

const formatPrice = (price, currency = 'JPY') => new Intl.NumberFormat('ja-JP', {
  style: 'currency',
  currency,
  maximumFractionDigits: 0,
}).format(price)

const hasValidAuthToken = (token) => {
  if (!token) return false
  const normalized = String(token).trim().toLowerCase()
  return normalized !== 'null' && normalized !== 'undefined'
}

export default function CheckoutPage({ cartItems, onUpdateQuantity, onRemoveItem, onClearCart }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [isLoggedIn, setIsLoggedIn] = useState(() => {
    const token = localStorage.getItem('access_token')
    return hasValidAuthToken(token)
  })
  const [showAuthModal, setShowAuthModal] = useState(!isLoggedIn)
  const [authStep, setAuthStep] = useState('choice') // 'choice', 'login', 'register'
  const [checkoutData, setCheckoutData] = useState(null)
  const [checkoutMessage, setCheckoutMessage] = useState('')
  const [couponCodeInput, setCouponCodeInput] = useState('')
  const [pointsInput, setPointsInput] = useState('0')
  const [quoteData, setQuoteData] = useState(null)
  const [quoteLoading, setQuoteLoading] = useState(false)
  const [quoteMessage, setQuoteMessage] = useState('')
  const [quoteDirty, setQuoteDirty] = useState(false)
  const [placeOrderLoading, setPlaceOrderLoading] = useState(false)
  const [appliedReward, setAppliedReward] = useState({ couponCode: '', points: 0 })
  const [availableCoupons, setAvailableCoupons] = useState([])
  const [couponLoading, setCouponLoading] = useState(false)
  const [couponLoadError, setCouponLoadError] = useState('')
  const [couponTouched, setCouponTouched] = useState(false)
  const [autoCouponCode, setAutoCouponCode] = useState('')
  const [deepLinkCouponCode, setDeepLinkCouponCode] = useState('')
  const [couponServerDiscounts, setCouponServerDiscounts] = useState({})
  const [couponRankingLoading, setCouponRankingLoading] = useState(false)
  const [scratchBonusPoints, setScratchBonusPoints] = useState(() => {
    const parsed = Number.parseInt(localStorage.getItem(SCRATCH_POINTS_STORAGE_KEY) || '0', 10)
    return Number.isFinite(parsed) && parsed > 0 ? parsed : 0
  })
  const checkoutItems = cartItems
  const currency = cartItems[0]?.currency || 'JPY'
  const fallbackProductTotal = checkoutItems.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0
  )
  const freeShippingThreshold = 3000
  const standardShippingFee = 550
  const checkoutSummary = checkoutData?.summary
  const productTotal = checkoutSummary?.items_total ?? fallbackProductTotal
  const qualifiesForFreeShipping = checkoutItems.length > 0 && productTotal >= freeShippingThreshold
  const shippingFee = checkoutSummary?.shipping_fee ?? (checkoutItems.length && !qualifiesForFreeShipping ? standardShippingFee : 0)
  const orderTotal = checkoutSummary?.order_total ?? (checkoutItems.length ? productTotal + shippingFee : 0)
  const pointsToEarn = checkoutSummary?.points_to_earn ?? (checkoutItems.length ? Math.floor(productTotal / 100) : 0)
  const availablePoints = checkoutSummary?.available_points ?? 0
  const effectiveCouponDiscount = quoteData?.coupon_discount ?? 0
  const effectivePointsDiscount = quoteData?.points_discount ?? 0
  const effectiveOrderTotal = quoteData?.order_total ?? orderTotal
  const effectivePointsRedeemed = quoteData?.points_redeemed ?? 0
  const deliveryAddress = checkoutData?.delivery_address
  const paymentMethod = checkoutData?.payment_method
  const shippingOptions = checkoutData?.shipping_options || []
  const deliveryDate = 'Jul 2, 2026'
  const selectedCoupon = availableCoupons.find((item) => item.coupon_code === couponCodeInput.trim()) || null

  const estimateCouponDiscount = (coupon) => {
    const itemsTotal = Number(productTotal || 0)
    const shipping = Number(shippingFee || 0)
    const value = Number(coupon.discount_value || 0)
    const maxDiscount = coupon.max_discount_amount != null ? Number(coupon.max_discount_amount) : null

    if (coupon.discount_type === 'PERCENT') {
      const raw = itemsTotal * (value / 100)
      return maxDiscount != null ? Math.min(raw, maxDiscount) : raw
    }
    if (coupon.discount_type === 'FIXED') {
      return Math.min(value, itemsTotal)
    }
    if (coupon.discount_type === 'FREE_SHIPPING') {
      return Math.max(shipping, 0)
    }
    return 0
  }

  const couponWallet = useMemo(() => {
    const now = Date.now()
    return availableCoupons.map((coupon) => {
      const minOrder = Number(coupon.min_order_amount || 0)
      const expiresAtMs = coupon.expires_at ? Date.parse(coupon.expires_at) : null
      const isExpired = Number.isFinite(expiresAtMs) ? expiresAtMs <= now : false
      const minOrderMet = Number(productTotal || 0) >= minOrder
      const reason = isExpired
        ? 'Expired'
        : (!minOrderMet ? `Minimum order ${formatPrice(minOrder, currency)} required` : '')
      const isEligible = !isExpired && minOrderMet
      const estimatedDiscount = isEligible ? estimateCouponDiscount(coupon) : 0

      return {
        ...coupon,
        isEligible,
        reason,
        estimatedDiscount,
      }
    })
  }, [availableCoupons, currency, productTotal, shippingFee])

  const getRankedCouponDiscount = (coupon) => {
    const serverDiscount = couponServerDiscounts[coupon.coupon_code]
    if (Number.isFinite(serverDiscount)) return Number(serverDiscount)
    return Number(coupon.estimatedDiscount || 0)
  }

  const bestCouponSuggestion = useMemo(() => {
    const eligible = couponWallet.filter((coupon) => coupon.isEligible)
    if (!eligible.length) return null

    const withServerScore = eligible.filter((coupon) => Number.isFinite(couponServerDiscounts[coupon.coupon_code]))
    if (withServerScore.length > 0) {
      return withServerScore.reduce((best, current) => {
        if (!best) return current
        if (couponServerDiscounts[current.coupon_code] > couponServerDiscounts[best.coupon_code]) return current
        return best
      }, null)
    }

    return eligible.reduce((best, current) => {
      if (!best) return current
      if (current.estimatedDiscount > best.estimatedDiscount) return current
      return best
    }, null)
  }, [couponServerDiscounts, couponWallet])

  const formatCouponOption = (coupon) => {
    const value = Number(coupon.discount_value || 0)
    if (coupon.discount_type === 'PERCENT') {
      return `${coupon.coupon_code} · ${value}% OFF`
    }
    if (coupon.discount_type === 'FIXED') {
      return `${coupon.coupon_code} · ${formatPrice(value, currency)} OFF`
    }
    if (coupon.discount_type === 'FREE_SHIPPING') {
      return `${coupon.coupon_code} · Free Shipping`
    }
    return coupon.coupon_code
  }

  const formatCouponExpiry = (iso) => {
    if (!iso) return 'No expiry'
    const parsed = Date.parse(iso)
    if (!Number.isFinite(parsed)) return 'No expiry'
    return `Expires ${new Date(parsed).toLocaleDateString('en-CA')}`
  }

  const clearDeepLinkCouponParam = () => {
    const params = new URLSearchParams(location.search)
    if (!params.has('coupon')) return

    params.delete('coupon')
    const nextSearch = params.toString()
    navigate(
      {
        pathname: location.pathname,
        search: nextSearch ? `?${nextSearch}` : '',
      },
      { replace: true }
    )
  }

  // Sync auth state and handle login success
  useEffect(() => {
    const syncAuth = () => {
      const token = localStorage.getItem('access_token')
      const loggedIn = hasValidAuthToken(token)
      setIsLoggedIn(loggedIn)
      if (loggedIn && showAuthModal) {
        // User just logged in, close modal and refresh cart to trigger merge
        setShowAuthModal(false)
        setAuthStep('choice')
        // Refresh cart to ensure guest items are merged
        if (typeof getCart === 'function') {
          getCart().catch(() => {
            // Silent fail, cart will be loaded normally
          })
        }
      }
    }

    syncAuth()
    window.addEventListener('storage', syncAuth)
    window.addEventListener('focus', syncAuth)

    return () => {
      window.removeEventListener('storage', syncAuth)
      window.removeEventListener('focus', syncAuth)
    }
  }, [showAuthModal])

  useEffect(() => {
    const params = new URLSearchParams(location.search)
    const linkedCoupon = (params.get('coupon') || '').trim().toUpperCase()
    if (linkedCoupon) {
      setCouponTouched(true)
      setCouponCodeInput(linkedCoupon)
      setDeepLinkCouponCode(linkedCoupon)
      setQuoteMessage(`Coupon ${linkedCoupon} pre-selected from your wallet. Validating now...`)
      return
    }

    // Fix #1: Auto-apply coupon won from spin wheel
    const spinWonCode = (sessionStorage.getItem('wknd-spin-won-code') || '').trim().toUpperCase()
    if (spinWonCode && !couponCodeInput) {
      setCouponTouched(true)
      setCouponCodeInput(spinWonCode)
      setDeepLinkCouponCode(spinWonCode)
      setQuoteMessage(`🎉 Your spin-wheel reward ${spinWonCode} is being applied...`)
      // Clear from session so it doesn't reapply on future visits
      sessionStorage.removeItem('wknd-spin-won-code')
    }
  }, [location.search])

  useEffect(() => {
    if (!deepLinkCouponCode) return
    if (couponCodeInput.trim() !== deepLinkCouponCode) return
    if (quoteLoading) return

    applyRewardsQuote({ silent: true }).then((result) => {
      if (!result?.ok) {
        setQuoteMessage(`Coupon ${deepLinkCouponCode} could not be validated right now.`)
        clearDeepLinkCouponParam()
        setDeepLinkCouponCode('')
        return
      }

      const quote = result.quote || null
      if (quote && Number(quote.coupon_discount || 0) > 0) {
        setQuoteMessage(`Coupon ${deepLinkCouponCode} applied. You saved ${formatPrice(quote.coupon_discount || 0, currency)}.`)
      } else {
        const reason = quote?.coupon_message || 'This coupon is not eligible for your current cart.'
        setQuoteMessage(`Coupon ${deepLinkCouponCode} not applied: ${reason}`)
      }
      clearDeepLinkCouponParam()
      setDeepLinkCouponCode('')
    })
  }, [couponCodeInput, currency, deepLinkCouponCode, quoteLoading])

  useEffect(() => {
    let isMounted = true
    getCheckout()
      .then((res) => {
        if (isMounted) setCheckoutData(res.data || null)
      })
      .catch(() => {
        if (isMounted) {
          setCheckoutData(null)
          setCheckoutMessage('Checkout service is unavailable.')
        }
      })
    return () => { isMounted = false }
  }, [cartItems])

  useEffect(() => {
    let isMounted = true

    const loadCoupons = () => {
      setCouponLoading(true)
      setCouponLoadError('')
      getMyCoupons('ISSUED')
        .then((res) => {
          if (!isMounted) return
          const list = Array.isArray(res?.data?.items) ? res.data.items : []
          setAvailableCoupons(list)
        })
        .catch(() => {
          if (!isMounted) return
          setAvailableCoupons([])
          setCouponLoadError('Could not load your coupon wallet right now.')
        })
        .finally(() => {
          if (!isMounted) return
          setCouponLoading(false)
        })
    }

    loadCoupons()

    // Fix #4: Refresh wallet when spin wheel awards a new coupon
    const handleRewardEarned = () => loadCoupons()
    window.addEventListener('loyalty:reward-earned', handleRewardEarned)
    window.addEventListener('focus', handleRewardEarned)

    return () => {
      isMounted = false
      window.removeEventListener('loyalty:reward-earned', handleRewardEarned)
      window.removeEventListener('focus', handleRewardEarned)
    }
  }, [])

  useEffect(() => {
    const eligible = couponWallet.filter((coupon) => coupon.isEligible)
    if (eligible.length === 0 || checkoutItems.length === 0) {
      setCouponServerDiscounts({})
      return
    }

    let cancelled = false
    setCouponRankingLoading(true)

    Promise.all(
      eligible.map(async (coupon) => {
        try {
          const res = await getCheckoutQuote({
            coupon_code: coupon.coupon_code,
            points_to_redeem: 0,
          })
          const quote = res?.data || null
          const discount = Number(quote?.coupon_discount || 0)
          return [coupon.coupon_code, Number.isFinite(discount) ? discount : 0]
        } catch {
          return [coupon.coupon_code, null]
        }
      })
    )
      .then((rows) => {
        if (cancelled) return
        const next = {}
        rows.forEach(([code, discount]) => {
          next[code] = discount
        })
        setCouponServerDiscounts(next)
      })
      .finally(() => {
        if (cancelled) return
        setCouponRankingLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [checkoutItems.length, couponWallet])

  useEffect(() => {
    if (couponTouched) return
    if (!bestCouponSuggestion) return
    if (couponCodeInput.trim()) return
    if (checkoutItems.length === 0) return

    setAutoCouponCode(bestCouponSuggestion.coupon_code)
    setCouponCodeInput(bestCouponSuggestion.coupon_code)
  }, [bestCouponSuggestion, checkoutItems.length, couponCodeInput, couponTouched])

  useEffect(() => {
    if (!autoCouponCode) return
    if (couponCodeInput.trim() !== autoCouponCode) return

    applyRewardsQuote({ silent: true }).then((result) => {
      if (result?.ok && result?.quote) {
        setQuoteMessage(`Best coupon auto-applied: ${autoCouponCode} saved ${formatPrice(result.quote.coupon_discount || 0, currency)}.`)
      }
      setAutoCouponCode('')
    })
  }, [autoCouponCode, couponCodeInput, currency])

  useEffect(() => {
    const currentCoupon = couponCodeInput.trim()
    const currentPoints = Math.max(0, Number.parseInt(pointsInput || '0', 10) || 0)
    if (currentCoupon !== appliedReward.couponCode || currentPoints !== appliedReward.points) {
      setQuoteDirty(true)
    }
  }, [appliedReward, couponCodeInput, pointsInput])

  useEffect(() => {
    const syncScratchPoints = () => {
      const parsed = Number.parseInt(localStorage.getItem(SCRATCH_POINTS_STORAGE_KEY) || '0', 10)
      setScratchBonusPoints(Number.isFinite(parsed) && parsed > 0 ? parsed : 0)
    }

    syncScratchPoints()
    window.addEventListener('storage', syncScratchPoints)

    return () => {
      window.removeEventListener('storage', syncScratchPoints)
    }
  }, [])

  const increaseQuantity = (id) => {
    const item = cartItems.find((cartItem) => cartItem.id === id)
    if (item) onUpdateQuantity(id, item.quantity + 1)
  }

  const decreaseQuantity = (id) => {
    const item = cartItems.find((cartItem) => cartItem.id === id)
    if (item && item.quantity > 1) onUpdateQuantity(id, item.quantity - 1)
  }

  const removeItem = (id) => {
    onRemoveItem(id)
  }

  const applyRewardsQuote = async ({ silent = false } = {}) => {
    const couponCode = couponCodeInput.trim()
    const requestedPoints = Math.max(0, Number.parseInt(pointsInput || '0', 10) || 0)

    if (!couponCode && requestedPoints <= 0) {
      setQuoteData(null)
      setAppliedReward({ couponCode: '', points: 0 })
      setQuoteDirty(false)
      if (!silent) setQuoteMessage('Rewards reset. Add a coupon or points to get a quote.')
      return { ok: true, payload: { couponCode: '', points: 0 }, quote: null }
    }

    setQuoteLoading(true)
    if (!silent) setQuoteMessage('')
    try {
      const res = await getCheckoutQuote({
        coupon_code: couponCode || null,
        points_to_redeem: requestedPoints,
      })
      const quote = res?.data || null
      if (!quote) {
        if (!silent) setQuoteMessage('Could not calculate quote. Please try again.')
        return { ok: false }
      }

      setQuoteData(quote)
      const applied = {
        couponCode: quote.coupon_code || '',
        points: Number.isFinite(quote.points_redeemed) ? quote.points_redeemed : 0,
      }
      setAppliedReward(applied)
      setQuoteDirty(false)

      if (!silent) {
        const parts = []
        if ((quote.coupon_discount || 0) > 0) parts.push(`Coupon saved ${formatPrice(quote.coupon_discount, currency)}`)
        if ((quote.points_discount || 0) > 0) parts.push(`Points saved ${formatPrice(quote.points_discount, currency)}`)
        if (parts.length) {
          setQuoteMessage(`${parts.join(' · ')}.`)
        } else {
          const reasons = [quote.coupon_message, quote.points_message].filter(Boolean)
          setQuoteMessage(reasons.length ? reasons.join(' · ') : 'No reward discount was applied.')
        }
      }
      return { ok: true, payload: applied, quote }
    } catch {
      if (!silent) setQuoteMessage('Could not calculate quote. Please try again.')
      return { ok: false }
    } finally {
      setQuoteLoading(false)
    }
  }

  const handlePlaceOrder = async () => {
    if (placeOrderLoading) return

    setPlaceOrderLoading(true)
    setCheckoutMessage('')

    let payload = {
      couponCode: appliedReward.couponCode,
      points: appliedReward.points,
    }

    if (quoteDirty || (!quoteData && (couponCodeInput.trim() || Number.parseInt(pointsInput || '0', 10) > 0))) {
      const quoteResult = await applyRewardsQuote({ silent: true })
      if (!quoteResult.ok) {
        setCheckoutMessage('Could not place order because quote validation failed.')
        setPlaceOrderLoading(false)
        return
      }
      payload = quoteResult.payload
    }

    let orderId = `ORD-${Date.now().toString(36).toUpperCase()}`
    try {
      const res = await placeOrder({
        coupon_code: payload.couponCode || null,
        points_to_redeem: payload.points || 0,
        idempotency_key: `web-checkout-${Date.now()}`,
      })
      if (res?.data?.order_id) orderId = res.data.order_id
    } catch {
      setCheckoutMessage('Order placement failed. Your coupon/points were safely released. Please retry.')
      setPlaceOrderLoading(false)
      return
    }

    // Persist a snapshot of this order for the Order History page.
    try {
      const record = {
        orderId,
        date: new Date().toISOString(),
        currency,
        items: checkoutItems.map((item) => ({
          productId: item.productId,
          name: item.name,
          price: item.price,
          quantity: item.quantity,
          currency: item.currency,
          image: item.image,
          sellerName: item.sellerName,
        })),
        productTotal,
        shippingFee,
        orderTotal: effectiveOrderTotal,
        couponDiscount: effectiveCouponDiscount,
        pointsDiscount: effectivePointsDiscount,
        couponCode: payload.couponCode || null,
        pointsRedeemed: payload.points || 0,
      }
      const raw = localStorage.getItem('order_history')
      const existing = raw ? JSON.parse(raw) : []
      const list = Array.isArray(existing) ? existing : []
      list.unshift(record) // newest first
      localStorage.setItem('order_history', JSON.stringify(list))
    } catch {
      // Ignore storage errors; still complete the checkout.
    }

    try {
      await onClearCart?.()
    } catch {
      // Ignore clear-cart errors; proceed to the confirmation page.
    }

    setPlaceOrderLoading(false)
    navigate('/order-complete')
  }

  return (
    <main className="checkout-page">
      {/* Auth Modal - shown if user is not logged in */}
      {showAuthModal && (
        <div className="checkout-auth-modal-overlay">
          <div className="checkout-auth-modal">
            {authStep === 'choice' && (
              <div className="checkout-auth-choice">
                <h2>Complete Your Order</h2>
                <p>To checkout, please sign in to your account or create a new one.</p>
                <div className="checkout-auth-options">
                  <button
                    type="button"
                    className="checkout-auth-button checkout-auth-login"
                    onClick={() => setAuthStep('login')}
                  >
                    Sign In
                  </button>
                  <button
                    type="button"
                    className="checkout-auth-button checkout-auth-register"
                    onClick={() => setAuthStep('register')}
                  >
                    Create Account
                  </button>
                </div>
              </div>
            )}

            {authStep === 'login' && (
              <div className="checkout-auth-form">
                <button
                  type="button"
                  className="checkout-auth-back"
                  onClick={() => setAuthStep('choice')}
                  aria-label="Back to choices"
                >
                  ← Back
                </button>
                <Login
                  onLogin={(userIdentifier) => {
                    // Login success - modal will close automatically via useEffect
                  }}
                />
              </div>
            )}

            {authStep === 'register' && (
              <div className="checkout-auth-form">
                <button
                  type="button"
                  className="checkout-auth-back"
                  onClick={() => setAuthStep('choice')}
                  aria-label="Back to choices"
                >
                  ← Back
                </button>
                <Register
                  onRegister={(userIdentifier) => {
                    // Register success - modal will close automatically via useEffect
                  }}
                />
              </div>
            )}
          </div>
        </div>
      )}

      <div className="checkout-container">
        <button
          type="button"
          className="checkout-back-button"
          onClick={() => navigate(-1)}
        >
          <span aria-hidden="true">&larr;</span> Back
        </button>
        <div className="checkout-layout">
          <div className="checkout-main-column">
            <section className="checkout-card checkout-address-card">
              <div>
                <h2>Delivering to {deliveryAddress?.name || 'SHIRO FUKADA'}</h2>
                <p>{deliveryAddress ? `${deliveryAddress.postal_code}, ${deliveryAddress.address_line}` : '260-0001, Gifu-ken, 1000 Shimmachi Chuo-ku, Japan'}</p>
                <button type="button" className="checkout-link-button">Add delivery instructions</button>
              </div>
              <button type="button" className="checkout-link-button">Change</button>
            </section>

            <section className="checkout-card checkout-payment-card">
              <div>
                <h2>Paying with {paymentMethod?.type || 'Visa'} {paymentMethod?.last4 || '8845'}</h2>
                <p>Installments available (depending on your card)</p>
                <p className="checkout-payment-points">{availablePoints > 0 ? `${availablePoints.toLocaleString()} pt available to redeem` : 'No points available yet — earn on your first order!'}</p>
                {scratchBonusPoints > 0 && <p className="checkout-payment-points checkout-payment-points-bonus">Scratch bonus applied: +{scratchBonusPoints} pt</p>}
                <div className="checkout-reward-controls">
                  <label htmlFor="checkout-coupon">Enter coupon code (letters + numbers)</label>
                  <input
                    id="checkout-coupon"
                    type="text"
                    value={couponCodeInput}
                    onChange={(event) => {
                      setCouponTouched(true)
                      setCouponCodeInput(event.target.value.toUpperCase())
                    }}
                    placeholder="e.g. SPIN20-AB12CD"
                  />
                  <label htmlFor="checkout-coupon-wallet">Or choose from your wallet</label>
                  <select
                    id="checkout-coupon-wallet"
                    value={couponCodeInput.trim()}
                    onChange={(event) => {
                      setCouponTouched(true)
                      setCouponCodeInput(event.target.value)
                    }}
                    disabled={couponLoading || couponWallet.length === 0}
                  >
                    <option value="">{couponLoading ? 'Loading coupons...' : 'Select a coupon'}</option>
                    {couponWallet.map((coupon) => (
                      <option key={coupon.coupon_code} value={coupon.coupon_code} disabled={!coupon.isEligible}>
                        {coupon.isEligible ? formatCouponOption(coupon) : `${formatCouponOption(coupon)} · Not eligible: ${coupon.reason}`}
                      </option>
                    ))}
                  </select>
                  {couponLoadError && <p className="checkout-reward-message checkout-reward-message-error">{couponLoadError}</p>}
                  {!!bestCouponSuggestion && !couponTouched && (
                    <p className="checkout-reward-coupon-meta">
                      Best suggestion: {bestCouponSuggestion.coupon_code} ({Number.isFinite(couponServerDiscounts[bestCouponSuggestion.coupon_code]) ? 'server-validated' : 'estimated'} save {formatPrice(getRankedCouponDiscount(bestCouponSuggestion), currency)})
                    </p>
                  )}
                  {couponRankingLoading && (
                    <p className="checkout-reward-coupon-meta">Refreshing server-validated coupon ranking...</p>
                  )}
                  {couponWallet.length > 0 && (
                    <div className="checkout-coupon-wallet-list" aria-label="Coupon wallet options">
                      {couponWallet.map((coupon) => (
                        <button
                          key={`wallet-${coupon.coupon_code}`}
                          type="button"
                          className={`checkout-coupon-wallet-item${couponCodeInput.trim() === coupon.coupon_code ? ' is-selected' : ''}`}
                          disabled={!coupon.isEligible}
                          onClick={() => {
                            setCouponTouched(true)
                            setCouponCodeInput(coupon.coupon_code)
                          }}
                        >
                          <span className="checkout-coupon-wallet-code">{coupon.coupon_code}</span>
                          <span className="checkout-coupon-wallet-title">{coupon.title}</span>
                          <span className="checkout-coupon-wallet-badges">
                            <span className="checkout-coupon-badge">{coupon.is_stackable ? 'Stackable' : 'Non-stackable'}</span>
                            <span className="checkout-coupon-badge">{formatCouponExpiry(coupon.expires_at)}</span>
                            <span className="checkout-coupon-badge">{Number.isFinite(couponServerDiscounts[coupon.coupon_code]) ? 'Server quote' : 'Estimated'}</span>
                          </span>
                          {coupon.isEligible ? (
                            <span className="checkout-coupon-wallet-estimate">Save {formatPrice(getRankedCouponDiscount(coupon), currency)}</span>
                          ) : (
                            <span className="checkout-coupon-wallet-reason">Not eligible: {coupon.reason}</span>
                          )}
                        </button>
                      ))}
                    </div>
                  )}
                  {selectedCoupon && (
                    <p className="checkout-reward-coupon-meta">
                      Selected: {selectedCoupon.title} · Min order {formatPrice(selectedCoupon.min_order_amount || 0, currency)} · {selectedCoupon.is_stackable ? 'Stackable' : 'Non-stackable'} · {formatCouponExpiry(selectedCoupon.expires_at)}
                    </p>
                  )}
                  <label htmlFor="checkout-points">Points to redeem {availablePoints > 0 ? `(max ${availablePoints.toLocaleString()} pt)` : ''}</label>
                  <input
                    id="checkout-points"
                    type="number"
                    min="0"
                    max={availablePoints}
                    step="100"
                    value={pointsInput}
                    onChange={(event) => setPointsInput(event.target.value)}
                    placeholder={availablePoints > 0 ? '0' : 'No points available'}
                    disabled={availablePoints === 0}
                  />
                  <button
                    type="button"
                    className="checkout-reward-apply"
                    onClick={() => applyRewardsQuote()}
                    disabled={quoteLoading || checkoutItems.length === 0}
                  >
                    {quoteLoading ? 'Calculating...' : 'Apply rewards'}
                  </button>
                  {quoteMessage && <p className="checkout-reward-message">{quoteMessage}</p>}
                </div>
              </div>
              <button type="button" className="checkout-link-button">Change</button>
            </section>

            <section className="checkout-card checkout-shipping-card" aria-label="Review items and shipping">
              <h2>Arriving {deliveryDate}</h2>
              <p>If you order in the next 8 hours and 37 minutes</p>

              {checkoutItems.length === 0 ? (
                <div className="checkout-empty">
                  <h3>No items selected</h3>
                  <p>Select items in your cart before placing an order.</p>
                  <button type="button" onClick={() => navigate('/cart')}>Back to Cart</button>
                </div>
              ) : (
                <div className="checkout-review-list">
                  {checkoutItems.map((item) => (
                    <article className="checkout-review-item" key={item.id}>
                      <div className="checkout-review-product">
                        <div className="checkout-review-image">
                          <img
                            src={item.image || inlineProductFallback}
                            alt={item.name}
                            onError={(e) => {
                              e.currentTarget.onerror = null
                              e.currentTarget.src = inlineProductFallback
                            }}
                          />
                        </div>

                        <div className="checkout-review-info">
                          <h3>{item.name}</h3>
                          <strong>{formatPrice(item.price * item.quantity, currency)}</strong>
                          <p className="checkout-prime-line">Prime</p>
                          <p>Ships from {item.sellerName}</p>
                          <p>Sold by {item.sellerName}</p>
                          <div className="checkout-quantity-pill" aria-label="Quantity">
                            <button
                              type="button"
                              className={item.quantity > 1 ? 'checkout-decrease-button' : 'checkout-remove-button'}
                              onClick={() => {
                                if (item.quantity > 1) {
                                  decreaseQuantity(item.id)
                                  return
                                }

                                removeItem(item.id)
                              }}
                              aria-label={item.quantity > 1 ? 'Decrease quantity' : 'Remove item'}
                            >
                              {item.quantity > 1 ? '-' : null}
                            </button>
                            <span>{item.quantity}</span>
                            <button
                              type="button"
                              onClick={() => increaseQuantity(item.id)}
                              aria-label="Increase quantity"
                            >
                              +
                            </button>
                          </div>
                        </div>
                      </div>

                      <div className="checkout-delivery-options">
                        {(shippingOptions.length ? shippingOptions : [
                          { id: 'fast', label: 'Fast', estimated_delivery: 'Tomorrow, Jul 2', fee: 0, selected: true },
                          { id: 'pick_date', label: 'Pick your date', estimated_delivery: 'Friday, Jul 3', fee: 0, selected: false },
                        ]).map((option) => (
                          <label key={option.id}>
                            <input type="radio" name={`delivery-${item.id}`} defaultChecked={option.selected} />
                            <span><strong>{option.label}</strong> {option.estimated_delivery}{option.id === 'pick_date' && <><br /><button type="button" className="checkout-link-button">Change date</button></>}</span>
                            <em>{option.fee === 0 ? 'FREE' : formatPrice(option.fee, currency)}</em>
                          </label>
                        ))}
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>

            <section className="checkout-card checkout-help-card" aria-label="Checkout information">
              <p>
                Do you need help? Explore our <button type="button" className="checkout-link-button">Help pages</button> or <button type="button" className="checkout-link-button">contact us</button>.
              </p>
              <p>
                For an item sold by HomeDeco: When you click the &quot;Place your order&quot; button, we will send you an email message acknowledging receipt of your order. Your contract to purchase an item will not be complete until we send you an email notifying you that the item has been shipped. Please refer to this page for information required under applicable commercial transaction rules.
              </p>
              <p>
                For further information on product quantities, see the Product Details page. Regarding when and how to pay, see <button type="button" className="checkout-link-button">Payment Methods</button>. For details on optional service costs and regular subscription prices, please also refer to the Product Details page.
              </p>
              <p>
                Please check the Product Details page for application periods for made-to-order products, invitation-only products, or items with application deadlines.
              </p>
              <p>
                Product Cancellations<br />
                For further information on canceling an order, see <button type="button" className="checkout-link-button">Cancel Order</button>. Regarding cancellations and timing of payment for pre-ordered products, see <button type="button" className="checkout-link-button">Pre-Order Terms</button>. For products with special cancellation or return conditions, please check the Product Details page.
              </p>
              <p>
                Return Policy<br />
                You may return unused, unopened merchandise within 30 days of delivery for a full refund, except where product-specific restrictions apply. For marketplace seller items, please review the seller return and refund terms.
              </p>
              <button type="button" className="checkout-link-button" onClick={() => navigate('/cart')}>Back to cart</button>
            </section>
          </div>

          <aside className="checkout-summary" aria-label="Payment details">
            <button type="button" className="checkout-summary-save-button" disabled={checkoutItems.length === 0 || placeOrderLoading} onClick={handlePlaceOrder}>
              {placeOrderLoading ? 'Placing order...' : 'Place your order'}
            </button>

            {checkoutMessage && <p className="checkout-service-message">{checkoutMessage}</p>}

            <p className="checkout-order-legal">
              By clicking the &quot;Place your order&quot; button, you place your order for the item after agreeing to HomeDeco&apos;s <button type="button" className="checkout-link-button">Terms and Conditions</button>, <button type="button" className="checkout-link-button">privacy notice</button> and other terms of sale. For prices, product details and seller information, please see each item&apos;s detail page.
            </p>

            <div className="checkout-summary-divider" />

            <div className="checkout-summary-row">
              <span>Items:</span>
              <strong>{formatPrice(productTotal, currency)}</strong>
            </div>
            <div className="checkout-summary-row">
              <span>Shipping &amp; handling:</span>
              <strong>{formatPrice(shippingFee, currency)}</strong>
            </div>
            <div className="checkout-summary-row">
              <span>Total:</span>
              <strong>{formatPrice(productTotal + shippingFee, currency)}</strong>
            </div>
            {effectiveCouponDiscount > 0 && (
              <div className="checkout-summary-row checkout-shipping-discount">
                <span>Coupon discount:</span>
                <strong>-{formatPrice(effectiveCouponDiscount, currency)}</strong>
              </div>
            )}
            {effectivePointsDiscount > 0 && (
              <div className="checkout-summary-row checkout-shipping-discount">
                <span>Points discount:</span>
                <strong>-{formatPrice(effectivePointsDiscount, currency)}</strong>
              </div>
            )}
            {qualifiesForFreeShipping && (
              <div className="checkout-summary-row checkout-shipping-discount">
                <span>Standard shipping is free for :</span>
                <strong>-{formatPrice(standardShippingFee, currency)}</strong>
              </div>
            )}

            <div className="checkout-summary-total">
              <span>Order total:</span>
              <strong>{formatPrice(effectiveOrderTotal, currency)}</strong>
            </div>

            <div className="checkout-summary-points">
              <span>Points to be earned:</span>
              <strong>+{pointsToEarn} pt</strong>
              {effectivePointsRedeemed > 0 && (
                <>
                  <span className="checkout-summary-points-line">Points redeemed:</span>
                  <strong className="checkout-summary-points-line">-{effectivePointsRedeemed} pt</strong>
                </>
              )}
              {scratchBonusPoints > 0 && (
                <>
                  <span className="checkout-summary-points-line">Scratch bonus:</span>
                  <strong className="checkout-summary-points-line">+{scratchBonusPoints} pt</strong>
                </>
              )}
              <button type="button" className="checkout-link-button">Breakdown</button>
            </div>
          </aside>
        </div>
      </div>
    </main>
  )
}