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

// Attach JWT token to every request if available
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// User Service — v1
export const registerUser = (data) => api.post('/users/register', data)
export const loginUser = (data) => api.post('/users/login', data)
export const loginWithOtp = (data) => api.post('/users/login-otp', data)


export const checkUserExists = (identifier) =>
  api.post('/users/check', { identifier })

export const sendOtp = (identifier) =>
  api.post('/users/send-otp', { identifier })

export const sendLoginOtp = (identifier) =>
  api.post('/users/send-login-otp', { identifier })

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
export const getCarouselImages = () => productApi.get('/products/carousel')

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

export default api
