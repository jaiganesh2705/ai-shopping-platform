import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { useState, useEffect } from 'react'
import Layout from './Layout'
import Home from './pages/Home'
import CategoryPage from './pages/CategoryPage'
import SearchResults from './pages/SearchResults'
import AiCollectionPage from './pages/AiCollectionPage'
import Login from './components/Login'
import Register from './components/Register'
import CartPage from './pages/CartPage'
import CheckoutPage from './pages/CheckoutPage'
import OrderCompletePage from './pages/OrderCompletePage'
import HelpPage from './pages/HelpPage'
import MyPage from './pages/MyPage'
import PointsCouponsPage from './pages/PointsCouponsPage'
import PersonalInformation from './pages/PersonalInformation'
import PersonalInfoDetail from './pages/PersonalInfoDetail'
import AccountAccess from './pages/AccountAccess'
import WishlistPage from './pages/WishlistPage'
import { addCartItem, clearCart, deleteCartItem, getCart, refreshProductImages, updateCartItem } from './services/api'
import AiCostPage from './pages/AiCostPage'
import OrderHistoryPage from './pages/OrderHistoryPage'
import { ThemeProvider } from './utils/ThemeContext'
import AemPopupMessage from './components/AemPopupMessage'
import EngagementPopups from './components/EngagementPopups'
import AiConcierge from './components/AiConcierge'
import './components/AemPopupMessage.css'
import './components/EngagementPopups.css'

const LOGGED_IN_POPUP_XF_PATH = '/content/experience-fragments/wknd/popup-offer/master'
const GUEST_POPUP_XF_PATH = '/content/experience-fragments/wknd/popup-guest-signup/master'

const hasValidAuthToken = (token) => {
  if (!token) return false
  const normalized = String(token).trim().toLowerCase()
  return normalized !== 'null' && normalized !== 'undefined'
}

// A GCS signed URL contains X-Goog-Signature / X-Goog-Expires query params
// and stops working after ~30 min. When the cart is loaded days later the
// stored URL would flash as a broken image before hydrateCartImages()
// overlays a fresh one — so we null it out here and let the placeholder
// show during the brief hydrate window instead.
const looksLikeStaleSignedUrl = (url) => {
  if (!url || typeof url !== 'string') return false
  return url.includes('X-Goog-Signature') || url.includes('X-Goog-Expires')
}

const mapCartItems = (items = []) => items.map((item) => {
  const rawImage = item.product_image_url || null
  return {
    id: item.cart_item_id,
    productId: item.product_id,
    name: item.product_name,
    price: Number(item.unit_price || 0),
    currency: item.currency || 'JPY',
    quantity: item.quantity || 1,
    image: looksLikeStaleSignedUrl(rawImage) ? null : rawImage,
    sellerName: item.seller_name || 'HomeDeco',
    shippingLabel: item.shipping_label || 'FREE delivery Tomorrow 5AM - 1PM',
  }
})

// Cart images stored on the cart line are signed GCS URLs with a short TTL
// (~30 min). Re-hydrate them from product-service on every cart response so
// thumbnails never turn into "No Image" placeholders once the signed URL
// expires. If the refresh call fails we silently keep whatever URL was on
// the cart line — the frontend fallback image still handles broken loads.
const hydrateCartImages = async (mappedItems) => {
  const productIds = Array.from(
    new Set(
      mappedItems
        .map((it) => Number(it.productId))
        .filter((id) => Number.isInteger(id) && id > 0),
    ),
  )
  if (productIds.length === 0) return mappedItems
  try {
    const res = await refreshProductImages(productIds)
    const freshByPid = new Map()
    for (const row of res?.data?.items || []) {
      if (row?.product_id && row?.image_url) {
        freshByPid.set(Number(row.product_id), row.image_url)
      }
    }
    if (freshByPid.size === 0) return mappedItems
    return mappedItems.map((it) => {
      const fresh = freshByPid.get(Number(it.productId))
      return fresh ? { ...it, image: fresh } : it
    })
  } catch {
    return mappedItems
  }
}

export default function App() {
  const [userEmail, setUserEmail] = useState(null)
  const [isLoggedIn, setIsLoggedIn] = useState(false)
  const [isAuthReady, setIsAuthReady] = useState(false)
  const [cartItems, setCartItems] = useState([])
  const [cartLoading, setCartLoading] = useState(true)
  const [cartMessage, setCartMessage] = useState('')

  useEffect(() => {
    if (!cartMessage) return undefined

    const timer = window.setTimeout(() => {
      setCartMessage('')
    }, 2600)

    return () => window.clearTimeout(timer)
  }, [cartMessage])

  // Check login state on app load from localStorage
  useEffect(() => {
    const syncAuthFromStorage = () => {
      const email = localStorage.getItem('userEmail')
      const token = localStorage.getItem('access_token')
      setUserEmail(email || null)
      setIsLoggedIn(hasValidAuthToken(token))
      setIsAuthReady(true)
    }

    syncAuthFromStorage()
    window.addEventListener('storage', syncAuthFromStorage)
    window.addEventListener('focus', syncAuthFromStorage)

    return () => {
      window.removeEventListener('storage', syncAuthFromStorage)
      window.removeEventListener('focus', syncAuthFromStorage)
    }
  }, [])

  const refreshCart = async ({ retries = 2, silent = false } = {}) => {
    if (!silent) setCartLoading(true)
    let lastError = null
    for (let attempt = 0; attempt <= retries; attempt += 1) {
      try {
        const res = await getCart()
        const mapped = mapCartItems(res.data?.items || [])
        // Show items immediately so the UI is snappy, then upgrade image
        // URLs in-place once the batch refresh returns fresh signed URLs.
        setCartItems(mapped)
        setCartLoading(false)
        const hydrated = await hydrateCartImages(mapped)
        setCartItems(hydrated)
        return
      } catch (err) {
        lastError = err
        // Exponential backoff for transient GKE / network hiccups so a single
        // failed request doesn't leave the cart looking empty forever.
        if (attempt < retries) {
          await new Promise((resolve) => setTimeout(resolve, 400 * (attempt + 1)))
        }
      }
    }
    setCartLoading(false)
    throw lastError
  }

  useEffect(() => {
    refreshCart().catch(() => {
      // Keep whatever items were already shown (usually empty on first load)
      // and let the periodic refresh below recover automatically.
      setCartMessage('Cart service is unavailable. Retrying…')
    })
  }, [])

  // Re-sync the cart when the tab regains focus so cross-tab changes (add
  // from another window, checkout in another tab) show up immediately.
  useEffect(() => {
    const onFocus = () => {
      refreshCart({ silent: true }).catch(() => {})
    }
    window.addEventListener('focus', onFocus)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') onFocus()
    })
    // Listen for cart:refresh events (e.g. from wishlist "Add to Cart")
    // The backend already added the item - we just need to reload the UI.
    const onCartRefresh = () => {
      refreshCart({ silent: true }).catch(() => {})
    }
    window.addEventListener('cart:refresh', onCartRefresh)
    return () => {
      window.removeEventListener('focus', onFocus)
      window.removeEventListener('cart:refresh', onCartRefresh)
    }
  }, [])

  const handleLogin = (email) => {
    setUserEmail(email)
    setIsLoggedIn(true)
    localStorage.setItem('userEmail', email)
    // On login the backend automatically merges the guest cart into the user
    // cart (because we now always send X-Session-Id). Refresh with retries
    // so the merged view lands in the UI reliably.
    refreshCart().catch(() => setCartMessage('Cart service is unavailable.'))
  }

  const handleLogout = () => {
    setUserEmail(null)
    setIsLoggedIn(false)
    localStorage.removeItem('userEmail')
    localStorage.removeItem('access_token')
    // Rotate the guest session id on logout so the next guest session
    // doesn't inherit the previous user's cart identifier.
    localStorage.removeItem('cart_session_id')
    setCartItems([])
    refreshCart().catch(() => setCartMessage('Cart service is unavailable.'))
  }

  const handleAddToCart = async (product) => {
    setCartMessage(`${product.title || product.name || 'Item'} added to cart.`)
    try {
      const detailImageUrl = Array.isArray(product.images) && product.images.length
        ? (product.images.find((img) => img.is_primary) || product.images[0]).image_url
        : null
      const resolvedImageUrl = detailImageUrl
        || product.primary_image_url
        || product.image_url
        || product.image
        || null

      const res = await addCartItem({
        product_id: product.id,
        product_name: product.title || product.name || 'HomeDeco Product',
        product_image_url: resolvedImageUrl,
        unit_price: Number(product.price || 0),
        currency: product.currency || 'JPY',
        quantity: 1,
        seller_name: product.seller_name || product.brand || 'HomeDeco',
        shipping_label: 'FREE delivery Tomorrow 5AM - 1PM',
      })
      const mapped = mapCartItems(res.data?.items || [])
      setCartItems(mapped)
      const hydrated = await hydrateCartImages(mapped)
      setCartItems(hydrated)
    } catch {
      setCartMessage('Unable to add item to cart.')
    }
  }

  const handleUpdateCartQuantity = async (id, quantity) => {
    try {
      const res = await updateCartItem(id, { quantity })
      const mapped = mapCartItems(res.data?.items || [])
      setCartItems(mapped)
      const hydrated = await hydrateCartImages(mapped)
      setCartItems(hydrated)
    } catch {
      setCartMessage('Unable to update cart item.')
    }
  }

  const handleRemoveCartItem = async (id) => {
    try {
      const res = await deleteCartItem(id)
      const mapped = mapCartItems(res.data?.items || [])
      setCartItems(mapped)
      const hydrated = await hydrateCartImages(mapped)
      setCartItems(hydrated)
    } catch {
      setCartMessage('Unable to remove cart item.')
    }
  }

  const handleClearCart = async () => {
    // Cart is cleared by checkout-service on the backend after order placement.
    // This just resets local React state so the UI reflects an empty cart immediately.
    setCartItems([])
  }

  const cartItemCount = cartItems.reduce((sum, item) => sum + item.quantity, 0)

  return (
    <ThemeProvider>
    <BrowserRouter>
      {isAuthReady && (
        <AemPopupMessage
          guestPopupFragmentPath={GUEST_POPUP_XF_PATH}
          loggedInPopupFragmentPath={LOGGED_IN_POPUP_XF_PATH}
        />
      )}
      <Routes>
        {/* Layout wraps all shopping pages — header and footer stay constant */}
        <Route element={<Layout userEmail={userEmail} isLoggedIn={isLoggedIn} onLogout={handleLogout} cartItemCount={cartItemCount} />}>
          <Route index element={<Home onAddToCart={handleAddToCart} />} />
          <Route path="/category/:slug" element={<CategoryPage onAddToCart={handleAddToCart} />} />
          <Route path="/search" element={<SearchResults onAddToCart={handleAddToCart} />} />
          <Route path="/ai-collection" element={<AiCollectionPage onAddToCart={handleAddToCart} />} />
          <Route path="/mypage" element={<MyPage userEmail={userEmail} />} />
          <Route path="/mypage/points-coupons" element={<PointsCouponsPage />} />
          <Route path="/mypage/personal-information" element={<PersonalInformation />} />
          <Route path="/mypage/personal-information/:section" element={<PersonalInfoDetail />} />
          <Route path="/mypage/order-history" element={<OrderHistoryPage />} />
          <Route path="/mypage/ai-cost" element={<AiCostPage />} />
          <Route
            path="/cart"
            element={(
              <CartPage
                cartItems={cartItems}
                cartLoading={cartLoading}
                onUpdateQuantity={handleUpdateCartQuantity}
                onRemoveItem={handleRemoveCartItem}
              />
            )}
          />
          <Route
            path="/checkout"
            element={(
              <CheckoutPage
                cartItems={cartItems}
                cartLoading={cartLoading}
                onUpdateQuantity={handleUpdateCartQuantity}
                onRemoveItem={handleRemoveCartItem}
                onClearCart={handleClearCart}
              />
            )}
          />
          <Route path="/order-complete" element={<OrderCompletePage />} />
          <Route path="/help" element={<HelpPage />} />
          <Route path="/wishlist" element={<WishlistPage />} />
        </Route>

        {/* Auth pages — standalone, no shared layout */}
        <Route path="/login" element={<Login onLogin={handleLogin} />} />
        <Route path="/reset-password" element={<AccountAccess />} />
        <Route path="/register" element={<Register />} />
      </Routes>

      {cartMessage && (
        <div className="hm010-cart-toast" role="status" aria-live="polite">
          {cartMessage}
        </div>
      )}

      <EngagementPopups
        isLoggedIn={isLoggedIn}
        userEmail={userEmail}
        cartItems={cartItems}
      />

      <AiConcierge onAddToCart={handleAddToCart} />
    </BrowserRouter>
    </ThemeProvider>
  )
}
