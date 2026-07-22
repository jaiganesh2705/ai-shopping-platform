import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import './CartPage.css'
import { inlineProductFallback } from '../utils/productHelpers'
import AemCartScratchBanner, { SCRATCH_POINTS_STORAGE_KEY } from '../components/AemCartScratchBanner'

const getStoredScratchPoints = () => {
  const parsed = Number.parseInt(localStorage.getItem(SCRATCH_POINTS_STORAGE_KEY) || '0', 10)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : 0
}

export default function CartPage({ cartItems, cartLoading = false, onUpdateQuantity, onRemoveItem }) {
  const navigate = useNavigate()
  const [selectedItemIds, setSelectedItemIds] = useState(() => new Set(cartItems.map((item) => item.id)))
  const [giftItemIds, setGiftItemIds] = useState(() => new Set())
  const [scratchBonusPoints, setScratchBonusPoints] = useState(() => getStoredScratchPoints())
  const previousCartIdsRef = useRef(new Set(cartItems.map((item) => item.id)))

  const freeShippingThreshold = 3000
  const currency = cartItems[0]?.currency || 'JPY'

  useEffect(() => {
    setSelectedItemIds((prevSelected) => {
      const cartIds = new Set(cartItems.map((item) => item.id))
      const nextSelected = new Set([...prevSelected].filter((id) => cartIds.has(id)))

      cartItems.forEach((item) => {
        if (!previousCartIdsRef.current.has(item.id)) nextSelected.add(item.id)
      })

      previousCartIdsRef.current = cartIds
      return nextSelected
    })
  }, [cartItems])

  useEffect(() => {
    setGiftItemIds((prevGiftItems) => {
      const cartIds = new Set(cartItems.map((item) => item.id))
      return new Set([...prevGiftItems].filter((id) => cartIds.has(id)))
    })
  }, [cartItems])

  const selectedItems = useMemo(() => {
    return cartItems.filter((item) => selectedItemIds.has(item.id))
  }, [cartItems, selectedItemIds])

  const subtotal = useMemo(() => {
    return selectedItems.reduce((sum, item) => sum + item.price * item.quantity, 0)
  }, [selectedItems])

  const qualifiesForFreeShipping = selectedItems.length > 0 && subtotal >= freeShippingThreshold
  const remainingForFreeShipping = Math.max(freeShippingThreshold - subtotal, 0)
  const selectedItemCount = selectedItems.reduce((sum, item) => sum + item.quantity, 0)
  const allItemsSelected = cartItems.length > 0 && selectedItemIds.size === cartItems.length
  const pointsToEarn = selectedItems.length ? Math.floor(subtotal / 100) : 0
  const orderGiftSelected = giftItemIds.size > 0

  const formatPrice = (price) => {
    return new Intl.NumberFormat('ja-JP', {
      style: 'currency',
      currency,
      maximumFractionDigits: 0,
    }).format(price)
  }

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

  const toggleItemSelection = (id) => {
    setSelectedItemIds((prevSelected) => {
      const nextSelected = new Set(prevSelected)
      if (nextSelected.has(id)) {
        nextSelected.delete(id)
      } else {
        nextSelected.add(id)
      }
      return nextSelected
    })
  }

  const toggleAllItems = () => {
    setSelectedItemIds(() => {
      if (allItemsSelected) return new Set()
      return new Set(cartItems.map((item) => item.id))
    })
  }

  const toggleItemGift = (id) => {
    setGiftItemIds((prevGiftItems) => {
      const nextGiftItems = new Set(prevGiftItems)
      if (nextGiftItems.has(id)) {
        nextGiftItems.delete(id)
      } else {
        nextGiftItems.add(id)
      }
      return nextGiftItems
    })
  }

  const proceedToCheckout = () => {
    navigate('/checkout')
  }

  return (
    <main className="cart-page">
      <div className="cart-container">
        <section className="cart-content">
          <div className="cart-heading">
            <div>
              <h1>Shopping Cart</h1>
              <button type="button" className="cart-text-button" onClick={toggleAllItems} disabled={cartItems.length === 0}>
                {allItemsSelected ? 'Deselect all items' : 'Select all items'}
              </button>
            </div>
            <span>Price</span>
          </div>

          {cartLoading && cartItems.length === 0 ? (
            <div className="cart-list" aria-busy="true" aria-live="polite">
              {[0, 1, 2].map((idx) => (
                <article className="cart-item cart-item--skeleton" key={`skeleton-${idx}`}>
                  <div className="cart-item-select">
                    <div className="cart-skel-box cart-skel-box--sm" />
                  </div>
                  <div className="cart-item-image">
                    <div className="cart-skel-box cart-skel-box--image" />
                  </div>
                  <div className="cart-item-detail">
                    <div className="cart-skel-line cart-skel-line--title" />
                    <div className="cart-skel-line cart-skel-line--sub" />
                    <div className="cart-skel-line cart-skel-line--sub" />
                  </div>
                  <div className="cart-item-price">
                    <div className="cart-skel-line cart-skel-line--price" />
                  </div>
                </article>
              ))}
            </div>
          ) : cartItems.length === 0 ? (
            <div className="cart-empty">
              <h2>Your cart is empty</h2>
              <p>Add items to continue shopping.</p>
            </div>
          ) : (
            <div className="cart-list">
              {cartItems.map((item) => (
                <article className="cart-item" key={item.id}>
                  <div className="cart-item-select">
                    <input
                      type="checkbox"
                      checked={selectedItemIds.has(item.id)}
                      onChange={() => toggleItemSelection(item.id)}
                      aria-label={`Select ${item.name}`}
                    />
                  </div>

                  <div className="cart-item-image">
                    <img
                      src={item.image || inlineProductFallback}
                      alt={item.name}
                        onError={(e) => {
                          e.currentTarget.onerror = null
                          e.currentTarget.src = inlineProductFallback
                        }}
                    />
                  </div>

                  <div className="cart-item-detail">
                    <h2>{item.name}</h2>
                    <p className="cart-stock-status">In Stock</p>
                    <p className="cart-prime-line">Prime</p>
                    <p className="cart-delivery-note">{item.shippingLabel}</p>

                    <label className="cart-item-gift-option">
                      <input
                        type="checkbox"
                        checked={giftItemIds.has(item.id)}
                        onChange={() => toggleItemGift(item.id)}
                      />
                      <span>This will be a gift</span>
                      <small>(Sender's name will be displayed)</small>
                      <button type="button" className="cart-action-link">Learn more</button>
                    </label>

                    <div className="cart-item-actions">
                      <div className="cart-quantity" aria-label="Quantity">
                        <button
                          type="button"
                          className={item.quantity > 1 ? 'cart-decrease-button' : 'cart-remove-button'}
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

                      <button type="button" className="cart-action-link" onClick={() => removeItem(item.id)}>
                        Delete
                      </button>
                      <button type="button" className="cart-action-link">Save for later</button>
                      <button type="button" className="cart-action-link">Share</button>
                    </div>
                  </div>

                  <p className="cart-item-price">
                    {formatPrice(item.price * item.quantity)}
                  </p>
                </article>
              ))}
            </div>
          )}
        </section>

        <div className="cart-summary-column">
          <aside className="cart-summary">
            <div className="cart-free-shipping">
              {qualifiesForFreeShipping && <span className="cart-free-shipping-icon" aria-hidden="true">✓</span>}
              <p>
                {remainingForFreeShipping > 0
                  ? `Add ${formatPrice(remainingForFreeShipping)} more for FREE Standard Shipping.`
                  : 'Your order qualifies for FREE Standard Shipping Restrictions apply.'}
                <small>Choose this option at checkout.</small>
              </p>
            </div>

            <h2>Subtotal ({selectedItemCount} item{selectedItemCount === 1 ? '' : 's'}): <strong>{formatPrice(subtotal)}</strong></h2>

            <p className="cart-points-line">Points to be earned: <strong>{pointsToEarn} pt</strong></p>
            {scratchBonusPoints > 0 && <p className="cart-points-line">Scratch bonus: <strong>+{scratchBonusPoints} pt</strong></p>}

            <label className="cart-gift-option">
              <input
                type="checkbox"
                checked={orderGiftSelected}
                readOnly
              />
              <span>This order contains a gift</span>
            </label>

            <button
              type="button"
              className="cart-checkout-button"
              disabled={selectedItems.length === 0}
              onClick={proceedToCheckout}
            >
              Proceed to Checkout
            </button>
          </aside>

          <AemCartScratchBanner onPointsResolved={setScratchBonusPoints} />
        </div>
      </div>
    </main>
  )
}
