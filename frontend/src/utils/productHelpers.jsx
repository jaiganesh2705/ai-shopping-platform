// Shared product helpers, constants, and UI components used by Home and CategoryPage

import { useEffect, useState } from 'react'
import { getCurrentUserId, getSessionId, logClickEvent } from '../services/api'
import WishlistHeartButton from '../components/WishlistHeartButton'

function ProductCartIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3 4h2.4l2.2 10.6c.1.6.6 1 1.2 1h8.9c.6 0 1.1-.4 1.3-1l1.6-7.2H6.1" />
      <circle cx="9.2" cy="19.3" r="1.3" />
      <circle cx="17.4" cy="19.3" r="1.3" />
    </svg>
  )
}

// Cache for signed URLs to avoid repeated API calls
let signedUrlCache = {}

// Function to fetch signed URLs from backend
export async function fetchCategoryImageSignedUrls(filenames) {
  try {
    // Must use /product-api/ prefix — nginx routes /api to user-service, not product-service
    const response = await fetch('/product-api/api/v1/categories/images/signed-urls', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filenames })
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const data = await response.json()
    // Cache the results
    signedUrlCache = { ...signedUrlCache, ...data.signed_urls }
    return data.signed_urls
  } catch (error) {
    console.error('Failed to fetch signed category image URLs:', error)
    return {}
  }
}

export const fallbackCategories = [
  'Bed', 'Sofa', 'Home Appliances', 'Lighting', 'Curtains', 'Table', 'Mattress',
  'Chair', 'Cushions and Covers', 'Kitchen Tools and Cookware', 'Carpets and Rugs',
  'Tableware and Cutlery', 'Daily Necessities', 'Baby and Kids Items', 'Office Furniture',
  'Outdoor and Travel Goods', 'Gardening Supplies', 'Laundry Supplies', 'Pet Supplies',
  'Beauty and Skin Care', 'Bath and Washroom Items', 'Cleaning Supplies', 'Toilet Items',
  'TV Stand and Living Room Storage', 'Kitchen Storage', 'Kitchen Cabinet', 'Home Decor', 'Bookshelf',
]

export const fallbackImageBySlug = {
  bed: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g1' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23e8d5c4;stop-opacity:1' /><stop offset='100%' style='stop-color:%23d4a574;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g1)'/><rect x='40' y='80' width='240' height='140' fill='%23f5e6d3' stroke='%238b7355' stroke-width='2'/><circle cx='100' cy='140' r='12' fill='%238b7355'/><circle cx='220' cy='140' r='12' fill='%238b7355'/><text x='50%' y='250' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Bed</text></svg>",
  sofa: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g2' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23c9b8d8;stop-opacity:1' /><stop offset='100%' style='stop-color:%23b399c6;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g2)'/><ellipse cx='160' cy='120' rx='90' ry='50' fill='%23d4c4e0' stroke='%236b5b7d' stroke-width='2'/><rect x='50' y='150' width='30' height='80' fill='%236b5b7d'/><rect x='240' y='150' width='30' height='80' fill='%236b5b7d'/><text x='50%' y='270' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Sofa</text></svg>",
  'home-appliances': "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g3' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23d5e8f7;stop-opacity:1' /><stop offset='100%' style='stop-color:%23b3d9f0;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g3)'/><rect x='60' y='80' width='200' height='150' rx='10' fill='%23e8f0f7' stroke='%232c3e50' stroke-width='2'/><circle cx='160' cy='160' r='25' fill='%232c3e50'/><rect x='90' y='200' width='140' height='20' fill='%232c3e50'/><text x='50%' y='270' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Appliances</text></svg>",
  lighting: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g4' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23fff8dc;stop-opacity:1' /><stop offset='100%' style='stop-color:%23ffd700;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g4)'/><circle cx='160' cy='100' r='50' fill='%23ffed4e' stroke='%23ffa500' stroke-width='2'/><path d='M 160 150 L 140 220 L 180 220 Z' fill='%23c0c0c0' stroke='%23808080' stroke-width='1'/><rect x='150' y='220' width='20' height='30' fill='%23808080'/><text x='50%' y='280' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Lighting</text></svg>",
  curtains: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g5' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23e6ccff;stop-opacity:1' /><stop offset='100%' style='stop-color:%23cc99ff;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g5)'/><path d='M 60 80 L 80 200 L 60 220 Z' fill='%239966cc' stroke='%236633cc' stroke-width='2'/><path d='M 260 80 L 240 200 L 260 220 Z' fill='%239966cc' stroke='%236633cc' stroke-width='2'/><line x1='60' y1='80' x2='260' y2='80' stroke='%23666' stroke-width='3'/><text x='50%' y='270' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Curtains</text></svg>",
  table: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g6' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23deb887;stop-opacity:1' /><stop offset='100%' style='stop-color:%23a0826d;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g6)'/><rect x='50' y='100' width='220' height='100' rx='5' fill='%23d2b48c' stroke='%23654321' stroke-width='2'/><rect x='70' y='200' width='20' height='50' fill='%23654321'/><rect x='230' y='200' width='20' height='50' fill='%23654321'/><text x='50%' y='270' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Table</text></svg>",
  mattress: "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><defs><linearGradient id='g7' x1='0%' y1='0%' x2='100%' y2='100%'><stop offset='0%' style='stop-color:%23e8d5c4;stop-opacity:1' /><stop offset='100%' style='stop-color:%23d4a574;stop-opacity:1' /></linearGradient></defs><rect width='100%' height='100%' fill='url(%23g7)'/><rect x='40' y='100' width='240' height='120' rx='10' fill='%23f5deb3' stroke='%238b4513' stroke-width='2'/><circle cx='80' cy='130' r='8' fill='%23fff' opacity='0.6'/><circle cx='160' cy='140' r='8' fill='%23fff' opacity='0.6'/><circle cx='240' cy='135' r='8' fill='%23fff' opacity='0.6'/><text x='50%' y='270' text-anchor='middle' fill='%23333' font-size='18' font-family='Arial' font-weight='bold'>Mattress</text></svg>",
}

export const inlineCategoryFallback = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><rect width='100%' height='100%' fill='%23ececec'/><text x='50%' y='50%' text-anchor='middle' dominant-baseline='middle' fill='%23777777' font-size='24' font-family='Arial'>Category</text></svg>"
export const inlineProductFallback = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='640' height='480'><rect width='100%' height='100%' fill='%23f2f2f2'/><text x='50%' y='50%' text-anchor='middle' dominant-baseline='middle' fill='%23808080' font-size='28' font-family='Arial'>No Image</text></svg>"

// Map of category keys to image filenames for backend signing
const curatedCategoryImageByKey = {
  'care & clean': 'care-clean.png',
  'dream space': 'dream-space.png',
  'lounge living': 'lounge-living.png',
  'sit & relax': 'sit-relax.png',
  'work & dine': 'work-dine.png',
  'bright living': 'bright-living.png',
  'style & decor': 'style-decor.png',
  'cook & serve': 'cook-serve.png',
  'smart kitchens': 'smart-kitchens.png',
  'festive picks': 'festive-picks.png',
  'garden & patio': 'garden-patio.png',
  'pet essentials': 'pet-essentials.png',
  'cozy fabrics': 'cozy-fabrics.png',
  'light control': 'light-control.png',
  'organize lite': 'organize-lite.png',
  'care-clean': 'care-clean.png',
  'dream-space': 'dream-space.png',
  'lounge-living': 'lounge-living.png',
  'sit-relax': 'sit-relax.png',
  'work-dine': 'work-dine.png',
  'bright-living': 'bright-living.png',
  'style-decor': 'style-decor.png',
  'cook-serve': 'cook-serve.png',
  'smart-kitchens': 'smart-kitchens.png',
  'festive-picks': 'festive-picks.png',
  'garden-patio': 'garden-patio.png',
  'pet-essentials': 'pet-essentials.png',
  'cozy-fabrics': 'cozy-fabrics.png',
  'light-control': 'light-control.png',
  'organize-lite': 'organize-lite.png',
}

export function getCategoryThumb(category) {
  const keyByTitle = (category?.title || '').trim().toLowerCase()
  const keyBySlug = (category?.slug || '').trim().toLowerCase()
  
  // First, check if we have a signed URL in cache
  const filenameByTitle = curatedCategoryImageByKey[keyByTitle]
  const filenameBySlug = curatedCategoryImageByKey[keyBySlug]
  
  if (filenameByTitle && signedUrlCache[filenameByTitle]) {
    return signedUrlCache[filenameByTitle]
  }
  if (filenameBySlug && signedUrlCache[filenameBySlug]) {
    return signedUrlCache[filenameBySlug]
  }
  
  // Fallback to database thumbnail or SVG placeholders
  return (
    category.thumbnail_url
    || fallbackImageBySlug[category.slug]
    || inlineCategoryFallback
  )
}

// Render star rating (e.g., 4.5 → ★★★★☆)
export function StarRating({ rating, count, showCount = true }) {
  const numRating = Number(rating || 0)
  const fullStars = Math.floor(numRating)
  const hasHalfStar = numRating % 1 >= 0.5
  const emptyStars = 5 - fullStars - (hasHalfStar ? 1 : 0)
  
  return (
    <span className="star-rating" title={`${numRating.toFixed(1)} stars (${count} reviews)`}>
      {'★'.repeat(fullStars)}
      {hasHalfStar && '⯨'}
      {'☆'.repeat(emptyStars)}
      {showCount && count > 0 && <span className="star-count"> ({count})</span>}
    </span>
  )
}

export function currencyFormat(value, currency = 'JPY') {
  const numeric = Number(value || 0)
  const normalizedCurrency = (currency || 'JPY').toUpperCase()
  const localeByCurrency = {
    JPY: 'ja-JP',
    INR: 'en-IN',
    USD: 'en-US',
    EUR: 'de-DE',
    GBP: 'en-GB',
  }
  const locale = localeByCurrency[normalizedCurrency] || 'en-US'
  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency: normalizedCurrency,
    maximumFractionDigits: 0,
  }).format(numeric)
}

export function ProductCard({ product, onSelect, onAddToCart, trackingContext = null }) {
  const reasonLabelMap = {
    because_you_clicked: 'Because you viewed similar items',
    because_you_viewed: 'Because you viewed similar items',
    because_in_your_cart: 'Because it is in your cart',
    similar_to_recent: 'Similar to your recent activity',
  }
  const recommendationLabel = product.reason_text || (product.reason ? (reasonLabelMap[product.reason] || 'Recommended for you') : null)
  const whyText = (product.ai_reason || recommendationLabel || '').trim()
  const intentKeywordText = Array.isArray(product.intent_keywords) && product.intent_keywords.length
    ? ` Keywords: ${product.intent_keywords.slice(0, 5).join(', ')}`
    : ''

  const handleSelect = () => {
    const userId = getCurrentUserId()
    const sessionId = getSessionId()
    logClickEvent({
      product_id: product.id,
      user_id: Number.isInteger(userId) ? userId : null,
      session_id: sessionId,
      query_text: trackingContext,
    })
      .then(() => {
        window.dispatchEvent(new CustomEvent('recommendation-click-logged', {
          detail: { productId: product.id, trackingContext },
        }))
      })
      .catch(() => {})

    onSelect(product.id)
  }

  return (
    <article
      className="hm010-product-card hm010-product-card-clickable"
      role="button"
      tabIndex={0}
      onClick={handleSelect}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          handleSelect()
        }
      }}
    >
      {/* Deal / editor badge — small ribbon at the top-left of the image */}
      {product.deal_kind === 'discount' && product.discount_pct > 0 && (
        <span className="hm010-deal-ribbon hm010-deal-ribbon--discount" aria-label={`${product.discount_pct}% off`}>
          -{product.discount_pct}%
        </span>
      )}
      {product.deal_kind === 'editors_pick' && (
        <span className="hm010-deal-ribbon hm010-deal-ribbon--editor" aria-label="Editor's pick">
          ★ Editor
        </span>
      )}

      {/* Wishlist heart button - top-right overlay on product image */}
      <div className="hm010-product-heart-wrap" onClick={(e) => e.stopPropagation()}>
        <WishlistHeartButton
          product={{
            id: product.id,
            name: product.title,
            image: product.primary_image_url,
            price: product.price,
            currency: product.currency,
          }}
          size="small"
        />
      </div>

      <img
        className="hm010-product-image"
        src={product.primary_image_url || inlineProductFallback}
        onError={(e) => {
          e.currentTarget.onerror = null
          e.currentTarget.src = inlineProductFallback
        }}
        alt={product.title}
        loading="lazy"
      />
      <p className="hm010-product-name">{product.title}</p>
      {product.rating_avg > 0 && (
        <p className="hm010-product-rating">
          <StarRating rating={product.rating_avg} count={product.rating_count} />
        </p>
      )}
      {recommendationLabel && (
        <p className="hm010-reco-badge" title={recommendationLabel}>{recommendationLabel}</p>
      )}
      {whyText && (
        <p className="hm010-why-wrap">
          <span
            className="hm010-why-pill"
            title={`${whyText}.${intentKeywordText}`}
            aria-label="Why this product"
          >
            Why this product
          </span>
        </p>
      )}
      <div className="hm010-product-row">
        <div className="hm010-product-price-block">
          <strong>{currencyFormat(product.price, product.currency)}</strong>
          {product.deal_kind === 'discount' && product.compare_at_price > 0 && (
            <span className="hm010-product-compare-price">
              {currencyFormat(product.compare_at_price, product.currency)}
            </span>
          )}
        </div>
        <button
          type="button"
          className="hm010-cart-btn"
          aria-label="Add to cart"
          onClick={(event) => {
            event.stopPropagation()
            onAddToCart?.(product)
          }}
        >
          <ProductCartIcon />
        </button>
      </div>
    </article>
  )
}

export function ProductDetailDrawer({ product, loading, onClose, onSelectSimilar, onAddToCart }) {
  const [quantity, setQuantity] = useState(1)
  const [reviews, setReviews] = useState([])
  const [reviewsLoading, setReviewsLoading] = useState(false)
  const [showReviews, setShowReviews] = useState(false)

  useEffect(() => {
    setQuantity(1)
    setShowReviews(false)
    setReviews([])
  }, [product?.id])

  // Import getProductReviews dynamically to avoid circular dependency
  const fetchReviews = async () => {
    if (showReviews || !product?.id) return
    try {
      setReviewsLoading(true)
      const { getProductReviews } = await import('../services/api')
      const res = await getProductReviews(product.id, 10, 0)
      setReviews(res.data?.reviews || [])
      setShowReviews(true)
    } catch (err) {
      console.error('Failed to fetch reviews:', err)
    } finally {
      setReviewsLoading(false)
    }
  }

  const decreaseQuantity = () => {
    setQuantity((current) => Math.max(1, current - 1))
  }

  const increaseQuantity = () => {
    setQuantity((current) => Math.min(99, current + 1))
  }

  return (
    <aside className={`hm010-drawer ${product || loading ? 'is-open' : ''}`} aria-hidden={!product && !loading}>
      <div className="hm010-drawer-head">
        <h3>Product Details</h3>
        <button type="button" onClick={onClose} className="hm010-drawer-close">✕</button>
      </div>

      {loading && <p className="hm010-drawer-loading">Loading product details...</p>}
      {!loading && !product && <p className="hm010-drawer-loading">Select a product to view details.</p>}

      {!loading && product && (
        <div className="hm010-drawer-body">
          <img
            className="hm010-drawer-hero"
            src={product.images?.[0]?.image_url || product.primary_image_url || inlineProductFallback}
            onError={(e) => {
              e.currentTarget.onerror = null
              e.currentTarget.src = inlineProductFallback
            }}
            alt={product.title}
          />
          <h4>{product.title}</h4>
          <p className="hm010-drawer-price">{currencyFormat(product.price, product.currency)}</p>
          
          {product.rating_avg > 0 && (
            <button
              type="button"
              className="hm010-drawer-rating-btn"
              onClick={fetchReviews}
              title="Click to view reviews"
            >
              <StarRating rating={product.rating_avg} count={product.rating_count} />
            </button>
          )}
          
          <div className="hm010-drawer-quantity" aria-label="Quantity">
            <button
              type="button"
              onClick={decreaseQuantity}
              disabled={quantity <= 1}
              aria-label="Decrease quantity"
            >
              -
            </button>
            <span>{quantity}</span>
            <button
              type="button"
              onClick={increaseQuantity}
              aria-label="Increase quantity"
            >
              +
            </button>
          </div>
          <button
            type="button"
            className="hm010-drawer-cart-btn"
            onClick={() => onAddToCart?.({ ...product, quantity })}
          >
            Add to Cart
          </button>
          {product.short_description && <p>{product.short_description}</p>}
          {product.description && <p className="hm010-drawer-description">{product.description}</p>}

          <div className="hm010-drawer-meta">
            <span>Category: {product.category_name || '-'}</span>
            <span>Brand: {product.brand || '-'}</span>
            <span>Stock: {product.stock_qty}</span>
          </div>

          {showReviews && (
            <div className="hm010-reviews-section">
              <h5>Customer Reviews ({reviews.length})</h5>
              {reviewsLoading && <p className="hm010-drawer-loading">Loading reviews...</p>}
              {!reviewsLoading && reviews.length === 0 && <p className="hm010-reviews-empty">No reviews yet.</p>}
              <div className="hm010-reviews-list">
                {reviews.map((review) => (
                  <div key={review.id} className="hm010-review-item">
                    <div className="hm010-review-header">
                      <span className="hm010-review-rating">
                        {'★'.repeat(review.rating)}{'☆'.repeat(5 - review.rating)}
                      </span>
                      {review.is_verified_purchase && <span className="hm010-verified-badge">✓ Verified</span>}
                    </div>
                    {review.title && <h6>{review.title}</h6>}
                    {review.review_text && <p className="hm010-review-text">{review.review_text}</p>}
                    <small className="hm010-review-meta">
                      {new Date(review.created_at).toLocaleDateString()} · Helpful: {review.helpful_count}
                    </small>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="hm010-similar-wrap">
            <h5>Similar Products</h5>
            {!product.similar_products?.length && (
              <p className="hm010-similar-empty">No similar products available.</p>
            )}
            <div className="hm010-similar-list">
              {(product.similar_products || []).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className="hm010-similar-item"
                  onClick={() => onSelectSimilar?.(item.id)}
                >
                  <img
                    src={item.image_url || inlineProductFallback}
                    onError={(e) => {
                      e.currentTarget.onerror = null
                      e.currentTarget.src = inlineProductFallback
                    }}
                    alt={item.title}
                    loading="lazy"
                  />
                  <span>{item.title}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </aside>
  )
}
