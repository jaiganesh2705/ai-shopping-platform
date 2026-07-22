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
import PersonalInformation from './pages/PersonalInformation'
import PersonalInfoDetail from './pages/PersonalInfoDetail'
import AccountAccess from './pages/AccountAccess'
import { addCartItem, clearCart, deleteCartItem, getCart, updateCartItem } from './services/api'
import AiCostPage from './pages/AiCostPage'
import OrderHistoryPage from './pages/OrderHistoryPage'
import { ThemeProvider } from './utils/ThemeContext'
import AemPopupMessage from './components/AemPopupMessage'
import EngagementPopups from './components/EngagementPopups'
import './components/AemPopupMessage.css'
import './components/EngagementPopups.css'

const LOGGED_IN_POPUP_XF_PATH = '/content/experience-fragments/wknd/popup-offer/master'
const GUEST_POPUP_XF_PATH = '/content/experience-fragments/wknd/popup-guest-signup/master'

const hasValidAuthToken = (token) => {
  if (!token) return false
  const normalized = String(token).trim().toLowerCase()
  return normalized !== 'null' && normalized !== 'undefined'
}

const mapCartItems = (items = []) => items.map((item) => ({
  id: item.cart_item_id,
  productId: item.product_id,
  name: item.product_name,
  price: Number(item.unit_price || 0),
  currency: item.currency || 'JPY',
  quantity: item.quantity || 1,
  image: item.product_image_url || null,
  sellerName: item.seller_name || 'HomeDeco',
  shippingLabel: item.shipping_label || 'FREE delivery Tomorrow 5AM - 1PM',
}))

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
        setCartItems(mapCartItems(res.data?.items || []))
        setCartLoading(false)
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
    return () => {
      window.removeEventListener('focus', onFocus)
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
      setCartItems(mapCartItems(res.data?.items || []))
    } catch {
      setCartMessage('Unable to add item to cart.')
    }
  }

  const handleUpdateCartQuantity = async (id, quantity) => {
    try {
      const res = await updateCartItem(id, { quantity })
      setCartItems(mapCartItems(res.data?.items || []))
    } catch {
      setCartMessage('Unable to update cart item.')
    }
  }

  const handleRemoveCartItem = async (id) => {
    try {
      const res = await deleteCartItem(id)
      setCartItems(mapCartItems(res.data?.items || []))
    } catch {
      setCartMessage('Unable to remove cart item.')
    }
  }

  const handleClearCart = async () => {
    try {
      await clearCart()
    } catch {
      // Ignore clear-cart errors; still empty the local cart state.
    }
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
    </BrowserRouter>
    </ThemeProvider>
  )
}
