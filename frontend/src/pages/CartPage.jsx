import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import './CartPage.css'
import { inlineProductFallback } from '../utils/productHelpers'

export default function CartPage({ cartItems, onUpdateQuantity, onRemoveItem }) {
  const navigate = useNavigate()

  const freeShippingThreshold = 3000
  const standardShippingFee = 550
  const currency = cartItems[0]?.currency || 'JPY'

  const subtotal = useMemo(() => {
    return cartItems.reduce((sum, item) => sum + item.price * item.quantity, 0)
  }, [cartItems])

  const qualifiesForFreeShipping = cartItems.length > 0 && subtotal >= freeShippingThreshold
  const shippingFee = cartItems.length && !qualifiesForFreeShipping ? standardShippingFee : 0
  const total = cartItems.length ? subtotal + shippingFee : 0
  const remainingForFreeShipping = Math.max(freeShippingThreshold - subtotal, 0)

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

  return (
    <main className="cart-page">
      <div className="cart-container">
        <section className="cart-content">
          <div className="cart-heading">
            <h1>Cart</h1>
            <p>{cartItems.length} item{cartItems.length === 1 ? '' : 's'} in your cart</p>
          </div>

          <div className="cart-free-shipping">
            <p>
              {remainingForFreeShipping > 0
                ? `Spend ${formatPrice(remainingForFreeShipping)} more to qualify for standard free shipping.`
                : 'Your order qualifies for standard free shipping.'}
            </p>
          </div>

          {cartItems.length === 0 ? (
            <div className="cart-empty">
              <h2>Your cart is empty</h2>
              <p>Add items to continue shopping.</p>
            </div>
          ) : (
            <div className="cart-list">
              {cartItems.map((item) => (
                <article className="cart-item" key={item.id}>
                  <div className="cart-item-image">
                    <img src={item.image || inlineProductFallback} alt={item.name} />
                  </div>

                  <div className="cart-item-detail">
                    <h2>{item.name}</h2>

                    <div className="cart-item-bottom">
                      <p className="cart-item-price">
                        {formatPrice(item.price)}
                      </p>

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
                    </div>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        <aside className="cart-summary">
          <h2>Order Summary</h2>

          <div className="cart-summary-row">
            <span>Subtotal</span>
            <strong>{formatPrice(subtotal)}</strong>
          </div>

          <div className="cart-summary-row">
            <span>Shipping Fee</span>
            <strong>{formatPrice(shippingFee)}</strong>
          </div>

          <div className="cart-summary-line" />

          <div className="cart-summary-row cart-total">
            <span>Total</span>
            <strong>{formatPrice(total)}</strong>
          </div>

          <button
            type="button"
            className="cart-checkout-button"
            disabled={cartItems.length === 0}
            onClick={() => navigate('/checkout')}
          >
            Proceed to Checkout
          </button>
        </aside>
      </div>
    </main>
  )
}
