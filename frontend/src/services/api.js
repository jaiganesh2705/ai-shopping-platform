import axios from 'axios'

// API versioning — all calls go through /api/v1/
const API_BASE = '/api/v1'

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
})

// Product Service — proxied through Vite as /product-api
const productApi = axios.create({
  baseURL: '/product-api/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

const cartApi = axios.create({
  baseURL: '/cart-api/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

const checkoutApi = axios.create({
  baseURL: '/checkout-api/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

const loyaltyApi = axios.create({
  baseURL: '/loyalty-api/api/v1',
  headers: { 'Content-Type': 'application/json' },
})

// Attach JWT token to every request if available
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

const ensureCartSessionId = () => {
  const existing = localStorage.getItem('cart_session_id')
  if (existing) return existing

  const next = `web-${Date.now()}-${Math.random().toString(36).slice(2)}`
  localStorage.setItem('cart_session_id', next)
  return next
}

// Create the guest session id eagerly at app startup so every cart request
// (including the very first one) carries the same identifier. This is what
// lets the backend merge the guest cart into the user cart the moment the
// user logs in.
try { ensureCartSessionId() } catch { /* localStorage disabled */ }

const attachCartHeaders = (config) => {
  const email = (localStorage.getItem('userEmail') || '').trim()
  // Always send the session id (even after login) so the backend can merge
  // any leftover guest cart items into the newly-authenticated user cart.
  config.headers['X-Session-Id'] = ensureCartSessionId()
  if (email) {
    config.headers['X-User-Id'] = email
  }
  return config
}

cartApi.interceptors.request.use(attachCartHeaders)
checkoutApi.interceptors.request.use(attachCartHeaders)
loyaltyApi.interceptors.request.use(attachCartHeaders)

// User Service — v1
export const registerUser = (data) => api.post('/users/register', data)
export const loginUser = (data) => api.post('/users/login', data)
export const loginWithOtp = (data) => api.post('/users/login-otp', data)
export const resetPassword = (data) => api.post('/users/reset-password', data)


export const checkUserExists = (identifier) =>
  api.post('/users/check', { identifier })

export const sendOtp = (identifier) =>
  api.post('/users/send-otp', { identifier })

export const sendLoginOtp = (identifier) =>
  api.post('/users/send-login-otp', { identifier })

export const getThemePreference = () =>
  api.get('/users/theme')

export const updateThemePreference = ({ themeId, aiThemeName = '', aiThemeVars = {} } = {}) =>
  api.put('/users/theme', {
    theme_id: themeId,
    ai_theme_name: aiThemeName,
    ai_theme_vars: aiThemeVars,
  })

// Product Service — v1
export const getCategories = () => productApi.get('/categories')

export const getProducts = ({ categorySlug, limit = 20, offset = 0 } = {}) =>
  productApi.get('/products', {
    params: {
      category_slug: categorySlug || undefined,
      limit,
      offset,
    },
  })

export const getProductDetail = (productId) => productApi.get(`/products/${productId}`)
export const refreshProductImages = (productIds = []) =>
  productApi.post('/products/images/batch', { product_ids: productIds })
export const getProductReviews = (productId, limit = 10, offset = 0) =>
  productApi.get(`/products/${productId}/reviews`, {
    params: { limit, offset },
  })
export const getCarouselImages = () => productApi.get('/products/carousel')
export const getLandingBanners = () => productApi.get('/products/landing-banners')

export const getAiUsageSummary = (days = 14) =>
  productApi.get('/ai/usage/summary', { params: { days } })

// Cart Service — v1
export const getCart = () => cartApi.get('/cart')

export const addCartItem = (data) => cartApi.post('/cart/items', data)

export const updateCartItem = (cartItemId, data) => cartApi.patch(`/cart/items/${cartItemId}`, data)

export const deleteCartItem = (cartItemId) => cartApi.delete(`/cart/items/${cartItemId}`)

export const clearCart = () => cartApi.delete('/cart')

// Checkout Service — v1
export const getCheckout = () => checkoutApi.get('/checkout')

export const getCheckoutQuote = (data = {}) => checkoutApi.post('/checkout/quote', data)

export const placeOrder = (data = {}) => checkoutApi.post('/checkout/place-order', data)

export const getOrderHistory = () => checkoutApi.get('/checkout/orders')

// Loyalty Service — v1
export const getLoyaltyMe = () => loyaltyApi.get('/loyalty/me')

export const getLoyaltyLedger = (limit = 20, offset = 0) =>
  loyaltyApi.get('/loyalty/me/ledger', {
    params: { limit, offset },
  })

export const getMyCoupons = (status = 'ISSUED') =>
  loyaltyApi.get('/coupon/me', {
    params: { status },
  })

export const claimSpinReward = ({
  campaignId = 'home-wheel-2026-08',
  sessionId,
  idempotencyKey,
} = {}) =>
  loyaltyApi.post('/engagement/rewards/spin/claim', {
    campaign_id: campaignId,
    session_id: sessionId,
    idempotency_key: idempotencyKey,
  })

export const claimScratchReward = ({
  campaignId = 'cart-scratch-2026-08',
  sessionId,
  idempotencyKey,
} = {}) =>
  loyaltyApi.post('/engagement/rewards/scratch/claim', {
    campaign_id: campaignId,
    session_id: sessionId,
    idempotency_key: idempotencyKey,
  })

// Fix #2: Migrate guest loyalty (coupons, points, spin history) to user after login
export const linkLoyaltySession = () => {
  const sessionId = localStorage.getItem('cart_session_id')
  if (!sessionId) return Promise.resolve({ data: { status: 'SKIPPED' } })
  return loyaltyApi.post('/loyalty/link-session', { session_id: sessionId })
}

// ─── Wishlist Service (cart-service backend) ─────────────────────────────
export const getWishlist = () => cartApi.get('/wishlist')

export const addToWishlist = (product) =>
  cartApi.post('/wishlist/items', {
    product_id: product.product_id ?? product.id,
    product_name: product.product_name ?? product.name,
    product_image_url: product.product_image_url ?? product.image,
    product_price: product.product_price ?? product.price,
    currency: product.currency || 'JPY',
    variant_label: product.variant_label || null,
  })

export const removeFromWishlist = (productId) =>
  cartApi.delete(`/wishlist/items/${productId}`)

export const moveWishlistItemToCart = (productId) =>
  cartApi.post(`/wishlist/items/${productId}/move-to-cart`)

export const mergeSessionWishlist = () => {
  const sessionId = localStorage.getItem('cart_session_id')
  if (!sessionId) return Promise.resolve({ data: { wishlist_id: 0, item_count: 0, items: [] } })
  return cartApi.post('/wishlist/merge-session', { session_id: sessionId })
}

// Search Service — v1
export const searchProducts = ({
  q = '',
  categoryId = undefined,
  brand = undefined,
  minPrice = undefined,
  maxPrice = undefined,
  inStock = false,
  sortBy = 'relevance',
  limit = 20,
  offset = 0,
} = {}) =>
  productApi.get('/search/products', {
    params: {
      q: q || undefined,
      category_id: categoryId,
      brand,
      min_price: minPrice,
      max_price: maxPrice,
      in_stock: inStock,
      sort_by: sortBy,
      limit,
      offset,
    },
  })

export const extractSearchIntent = (query = '') =>
  productApi.post('/search/intent', {
    query,
  })

// Conversational AI shopping concierge — one turn of chat.
export const sendChatMessage = ({ message, history = [], sessionId = null, context = {} } = {}) =>
  productApi.post('/search/ai-chat', {
    message,
    history,
    session_id: sessionId,
    context,
  })

// ─── Identity helpers ────────────────────────────────────────────────────────

// Returns numeric user_id from stored JWT payload, or null if not logged in.
export const getCurrentUserId = () => {
  try {
    const token = localStorage.getItem('access_token')
    if (!token) return null
    const payload = JSON.parse(atob(token.split('.')[1]))
    // User Service JWT uses 'sub' as numeric user id
    return payload?.sub ? parseInt(payload.sub, 10) : null
  } catch {
    return null
  }
}

// Returns a stable anonymous session ID persisted in sessionStorage.
export const getSessionId = () => {
  let sid = sessionStorage.getItem('search_session_id')
  if (!sid) {
    sid = 'sess_' + Date.now() + '_' + Math.random().toString(36).slice(2, 9)
    sessionStorage.setItem('search_session_id', sid)
  }
  return sid
}

// ─── Analytics endpoints ──────────────────────────────────────────────────────

export const logSearchQuery = (data) =>
  productApi.post('/analytics/search-log', data)

export const logClickEvent = (data) =>
  productApi.post('/analytics/click-log', data)

export const getPersonalizedRecommendations = ({ userId, sessionId, limit = 10 } = {}) =>
  productApi.get('/analytics/personalized-recommendations', {
    params: {
      user_id: userId ?? undefined,
      session_id: sessionId ?? undefined,
      limit,
    },
  })

export const getRecentlyViewedProducts = ({ userId, sessionId, limit = 10 } = {}) =>
  productApi.get('/analytics/recently-viewed', {
    params: {
      user_id: userId ?? undefined,
      session_id: sessionId ?? undefined,
      limit,
    },
  })

export const getProductRecommendations = (productId, limit = 10) =>
  productApi.get(`/analytics/recommendations/${productId}`, {
    params: { limit },
  })

export const getRecentlyViewed = ({ userId, sessionId, limit = 10 } = {}) =>
  productApi.get('/analytics/recently-viewed', {
    params: {
      user_id: userId ?? undefined,
      session_id: sessionId ?? undefined,
      limit,
    },
  })

export const getTrendingSearches = (limit = 10) =>
  productApi.get('/analytics/trending-searches', { params: { limit } })

export const getSearchSuggestions = (q = '', limit = 10) =>
  productApi.get('/search/suggestions', {
    params: { q, limit },
  })

export const getSearchSynonyms = (term = '') =>
  productApi.get('/search/synonyms', {
    params: { term },
  })

export const getSearchFilters = () =>
  productApi.get('/search/filters')

export const generateAITheme = (description) =>
  productApi.post('/search/generate-theme', { description }, { timeout: 60000 })

export const generateMascot = (query) =>
  productApi.post('/search/generate-mascot', { query }, { timeout: 60000 })

export const getAiCollection = ({
  prompt,
  heroTitle,
  heroImageUrl,
  seed,
  limit = 20,
} = {}) =>
  productApi.get('/search/ai-collection', {
    params: {
      prompt,
      hero_title: heroTitle || undefined,
      hero_image_url: heroImageUrl || undefined,
      seed: seed || 'default',
      limit,
    },
  })

export const getAiCollectionById = (collectionId) =>
  productApi.get(`/search/ai-collection/${encodeURIComponent(collectionId)}`)

export const getHomeAnnouncements = ({
  userId,
  sessionId,
  limit = 3,
  includeImages = true,
} = {}) =>
  productApi.get('/ads/home-announcements', {
    params: {
      user_id: userId ?? undefined,
      session_id: sessionId ?? undefined,
      limit,
      include_images: includeImages,
    },
  })

export const startBudgetGame = ({
  userId,
  sessionId,
  roomType = 'living-room',
  targetBudget = 40000,
  rounds = 3,
  optionsPerRound = 3,
} = {}) =>
  productApi.post('/ads/games/budget/start', {
    user_id: userId ?? undefined,
    session_id: sessionId ?? undefined,
    room_type: roomType,
    target_budget: targetBudget,
    rounds,
    options_per_round: optionsPerRound,
  })

export const submitBudgetGameRound = ({
  gameSessionId,
  roundNumber,
  selectedProductId,
} = {}) =>
  productApi.post('/ads/games/budget/submit', {
    game_session_id: gameSessionId,
    round_number: roundNumber,
    selected_product_id: selectedProductId,
  })

export const completeBudgetGame = ({ gameSessionId } = {}) =>
  productApi.post('/ads/games/budget/complete', {
    game_session_id: gameSessionId,
  })

export const logAiCollectionEvent = ({
  collectionId,
  productId,
  eventType,
  collectionItemId,
  userId,
  sessionId,
  contextQuery,
} = {}) =>
  productApi.post('/analytics/ai-collection-event', {
    collection_id: collectionId,
    product_id: productId,
    event_type: eventType,
    collection_item_id: collectionItemId,
    user_id: userId,
    session_id: sessionId,
    context_query: contextQuery,
  })

export default api
