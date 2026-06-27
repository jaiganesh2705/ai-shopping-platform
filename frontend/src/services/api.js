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

export default api
