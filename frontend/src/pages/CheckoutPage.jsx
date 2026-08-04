import './CheckoutPage.css'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getCheckout, placeOrder } from '../services/api'
import { inlineProductFallback } from '../utils/productHelpers'
import { SCRATCH_POINTS_STORAGE_KEY } from '../components/AemCartScratchBanner'

const formatPrice = (price, currency = 'JPY') => new Intl.NumberFormat('ja-JP', {
  style: 'currency',
  currency,
  maximumFractionDigits: 0,
}).format(price)

export default function CheckoutPage({ cartItems, onUpdateQuantity, onRemoveItem, onClearCart }) {
  const navigate = useNavigate()
  const [checkoutData, setCheckoutData] = useState(null)
  const [checkoutMessage, setCheckoutMessage] = useState('')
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
  const availablePoints = checkoutSummary?.available_points ?? 4180
  const deliveryAddress = checkoutData?.delivery_address
  const paymentMethod = checkoutData?.payment_method
  const shippingOptions = checkoutData?.shipping_options || []
  const deliveryDate = 'Jul 2, 2026'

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

  const handlePlaceOrder = async () => {
    let orderId = `ORD-${Date.now().toString(36).toUpperCase()}`
    try {
      const res = await placeOrder()
      if (res?.data?.order_id) orderId = res.data.order_id
    } catch {
      // Ignore order-service errors so the demo checkout still completes.
    }

    // Persist a snapshot of this order for the Order History page.
    try {
      const record = {
        orderId,
        date: new Date().toISOString(),
        currency,
        items: checkoutItems.map((item) => ({
          name: item.name,
          price: item.price,
          quantity: item.quantity,
          currency: item.currency,
          image: item.image,
          sellerName: item.sellerName,
        })),
        productTotal,
        shippingFee,
        orderTotal,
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

    navigate('/order-complete')
  }

  return (
    <main className="checkout-page">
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
                <button type="button" className="checkout-link-button">Use HomeDeco Points</button>
                <p className="checkout-payment-points">{availablePoints.toLocaleString()} pt available</p>
                {scratchBonusPoints > 0 && <p className="checkout-payment-points checkout-payment-points-bonus">Scratch bonus applied: +{scratchBonusPoints} pt</p>}
                <button type="button" className="checkout-link-button">Use a gift card, voucher, or promo code</button>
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
            <button type="button" className="checkout-summary-save-button" disabled={checkoutItems.length === 0} onClick={handlePlaceOrder}>
              Place your order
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
            {qualifiesForFreeShipping && (
              <div className="checkout-summary-row checkout-shipping-discount">
                <span>Standard shipping is free for :</span>
                <strong>-{formatPrice(standardShippingFee, currency)}</strong>
              </div>
            )}

            <div className="checkout-summary-total">
              <span>Order total:</span>
              <strong>{formatPrice(orderTotal, currency)}</strong>
            </div>

            <div className="checkout-summary-points">
              <span>Points to be earned:</span>
              <strong>+{pointsToEarn} pt</strong>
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