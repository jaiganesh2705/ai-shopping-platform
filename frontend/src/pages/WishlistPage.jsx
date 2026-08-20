import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  getWishlist,
  removeFromWishlist,
  moveWishlistItemToCart,
} from '../services/api'
import { setWishlistedIds } from '../components/WishlistHeartButton'
import { inlineProductFallback } from '../utils/productHelpers'
import './WishlistPage.css'

const formatPrice = (price, currency = 'JPY') =>
  new Intl.NumberFormat('ja-JP', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(Number(price) || 0)

export default function WishlistPage({ onAddToCart }) {
  const navigate = useNavigate()
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busyIds, setBusyIds] = useState(new Set())

  const loadWishlist = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await getWishlist()
      const wishlistItems = res?.data?.items || []
      setItems(wishlistItems)
      // Sync the cached product IDs so all heart buttons stay in sync
      setWishlistedIds(wishlistItems.map((it) => it.product_id))
    } catch {
      setError('Could not load your wishlist. Please try again.')
      setItems([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadWishlist()
    const handler = () => loadWishlist()
    window.addEventListener('focus', handler)
    return () => window.removeEventListener('focus', handler)
  }, [])

  const markBusy = (productId, isBusy) => {
    setBusyIds((prev) => {
      const next = new Set(prev)
      if (isBusy) next.add(productId)
      else next.delete(productId)
      return next
    })
  }

  const handleRemove = async (productId) => {
    if (busyIds.has(productId)) return
    markBusy(productId, true)

    // Optimistic
    const previous = items
    const nextItems = items.filter((it) => it.product_id !== productId)
    setItems(nextItems)
    setWishlistedIds(nextItems.map((it) => it.product_id))

    try {
      await removeFromWishlist(productId)
    } catch {
      // Rollback on error
      setItems(previous)
      setWishlistedIds(previous.map((it) => it.product_id))
      setError('Could not remove item. Please try again.')
    } finally {
      markBusy(productId, false)
    }
  }

  const handleAddToCart = async (item) => {
    if (busyIds.has(item.product_id)) return
    markBusy(item.product_id, true)
    try {
      // Move to cart via backend (adds to cart, removes from wishlist)
      await moveWishlistItemToCart(item.product_id)

      // Update local state
      const nextItems = items.filter((it) => it.product_id !== item.product_id)
      setItems(nextItems)
      setWishlistedIds(nextItems.map((it) => it.product_id))

      // Notify parent to refresh cart count in header
      if (onAddToCart) {
        onAddToCart({
          id: item.product_id,
          name: item.product_name,
          price: item.product_price,
          image: item.product_image_url,
        })
      }
      // Fire event for other pages
      window.dispatchEvent(new CustomEvent('cart:changed'))
    } catch {
      setError('Could not add item to cart. Please try again.')
    } finally {
      markBusy(item.product_id, false)
    }
  }

  if (loading) {
    return (
      <main className="wishlist-page">
        <div className="wishlist-container">
          <h1 className="wishlist-title">My Favorites</h1>
          <p className="wishlist-loading">Loading your favorites...</p>
        </div>
      </main>
    )
  }

  return (
    <main className="wishlist-page">
      <div className="wishlist-container">
        <h1 className="wishlist-title">My Favorites</h1>

        {error && <div className="wishlist-error">{error}</div>}

        {items.length === 0 ? (
          <div className="wishlist-empty">
            <div className="wishlist-empty-icon" aria-hidden="true">💝</div>
            <h2>Your favorites list is empty</h2>
            <p>
              Tap the heart on any product to save it here.
              Your favorites are kept safe across all your devices.
            </p>
            <button
              type="button"
              className="wishlist-empty-cta"
              onClick={() => navigate('/')}
            >
              Start Browsing
            </button>
          </div>
        ) : (
          <ul className="wishlist-list">
            {items.map((item) => (
              <li key={item.id} className="wishlist-item">
                <div className="wishlist-item-image">
                  <img
                    src={item.product_image_url || inlineProductFallback}
                    alt={item.product_name}
                    onError={(e) => {
                      e.currentTarget.onerror = null
                      e.currentTarget.src = inlineProductFallback
                    }}
                  />
                </div>

                <div className="wishlist-item-info">
                  <h3 className="wishlist-item-name">{item.product_name}</h3>
                  {item.variant_label && (
                    <div className="wishlist-item-variant">
                      <span className="wishlist-item-variant-label">Color</span>
                      <span className="wishlist-item-variant-value">{item.variant_label}</span>
                    </div>
                  )}
                  <div className="wishlist-item-price">
                    {formatPrice(item.product_price, item.currency)}
                  </div>
                  <button
                    type="button"
                    className="wishlist-item-add-cart"
                    onClick={() => handleAddToCart(item)}
                    disabled={busyIds.has(item.product_id)}
                  >
                    {busyIds.has(item.product_id) ? 'Adding...' : 'Add to Cart'}
                  </button>
                </div>

                <button
                  type="button"
                  className="wishlist-item-heart"
                  onClick={() => handleRemove(item.product_id)}
                  disabled={busyIds.has(item.product_id)}
                  aria-label="Remove from favorites"
                  title="Remove from favorites"
                >
                  <svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
                    <path d="M20.8 4.6c-1.9-1.8-4.9-1.7-6.7.2L12 7l-2.1-2.2C8.1 2.9 5.1 2.8 3.2 4.6 1.1 6.7 1.1 10 3.1 12l8.1 8.1c.4.4 1.1.4 1.5 0l8.1-8.1c2.1-2 2.1-5.3 0-7.4Z" />
                  </svg>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </main>
  )
}
