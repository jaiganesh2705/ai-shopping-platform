import { useEffect, useState } from 'react'
import { addToWishlist, removeFromWishlist } from '../services/api'
import './WishlistHeartButton.css'

/**
 * Global in-memory + localStorage cache of wishlisted product ids.
 * Prevents each button from doing its own API call.
 * Emits window event 'wishlist:changed' whenever the set is mutated
 * so header badge and other buttons can react.
 */
const CACHE_KEY = 'wishlist_product_ids'

const loadCache = () => {
  try {
    const raw = localStorage.getItem(CACHE_KEY)
    if (!raw) return new Set()
    return new Set(JSON.parse(raw))
  } catch {
    return new Set()
  }
}

let wishlistedIds = loadCache()

export const isProductWishlisted = (productId) => wishlistedIds.has(Number(productId))

export const setWishlistedIds = (ids) => {
  wishlistedIds = new Set(ids.map(Number))
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(Array.from(wishlistedIds)))
  } catch {
    // Silent
  }
  window.dispatchEvent(new CustomEvent('wishlist:changed', { detail: { count: wishlistedIds.size } }))
}

export const getWishlistCount = () => wishlistedIds.size

export default function WishlistHeartButton({
  product,
  size = 'medium', // 'small' | 'medium' | 'large'
  className = '',
  onChange,
}) {
  const productId = Number(product?.id ?? product?.product_id)
  const [isWishlisted, setIsWishlisted] = useState(() => isProductWishlisted(productId))
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const sync = () => setIsWishlisted(isProductWishlisted(productId))
    window.addEventListener('wishlist:changed', sync)
    return () => window.removeEventListener('wishlist:changed', sync)
  }, [productId])

  const handleClick = async (e) => {
    e.stopPropagation()
    e.preventDefault()
    if (busy || !productId) return

    setBusy(true)
    const wasWishlisted = isWishlisted

    // Optimistic update
    const nextSet = new Set(wishlistedIds)
    if (wasWishlisted) {
      nextSet.delete(productId)
    } else {
      nextSet.add(productId)
    }
    setWishlistedIds(Array.from(nextSet))

    try {
      if (wasWishlisted) {
        await removeFromWishlist(productId)
      } else {
        await addToWishlist({
          product_id: productId,
          product_name: product.name ?? product.product_name ?? 'Product',
          product_image_url: product.image ?? product.product_image_url ?? null,
          product_price: Number(product.price ?? product.product_price ?? 0),
          currency: product.currency || 'JPY',
          variant_label: product.variant_label || null,
        })
      }
      if (onChange) onChange(!wasWishlisted)
    } catch {
      // Rollback on failure
      setWishlistedIds(Array.from(wishlistedIds))
    } finally {
      setBusy(false)
    }
  }

  return (
    <button
      type="button"
      className={`wl-heart wl-heart--${size} ${isWishlisted ? 'wl-heart--active' : ''} ${className}`}
      onClick={handleClick}
      disabled={busy}
      aria-label={isWishlisted ? 'Remove from wishlist' : 'Add to wishlist'}
      title={isWishlisted ? 'Remove from wishlist' : 'Add to wishlist'}
    >
      <svg
        viewBox="0 0 24 24"
        aria-hidden="true"
        fill={isWishlisted ? 'currentColor' : 'none'}
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M20.8 4.6c-1.9-1.8-4.9-1.7-6.7.2L12 7l-2.1-2.2C8.1 2.9 5.1 2.8 3.2 4.6 1.1 6.7 1.1 10 3.1 12l8.1 8.1c.4.4 1.1.4 1.5 0l8.1-8.1c2.1-2 2.1-5.3 0-7.4Z" />
      </svg>
    </button>
  )
}
