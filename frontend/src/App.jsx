import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { useState, useEffect } from 'react'
import Layout from './Layout'
import Home from './pages/Home'
import CategoryPage from './pages/CategoryPage'
import SearchResults from './pages/SearchResults'
import Login from './components/Login'
import Register from './components/Register'
import CartPage from './pages/CartPage'
import CheckoutPage from './pages/CheckoutPage'

const CART_STORAGE_KEY = 'cartItems'

const readStoredCart = () => {
  try {
    const stored = localStorage.getItem(CART_STORAGE_KEY)
    return stored ? JSON.parse(stored) : []
  } catch {
    return []
  }
}

export default function App() {
  const [userEmail, setUserEmail] = useState(null)
  const [isLoggedIn, setIsLoggedIn] = useState(false)
  const [cartItems, setCartItems] = useState(readStoredCart)
  const [cartMessage, setCartMessage] = useState('')

  useEffect(() => {
    localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cartItems))
  }, [cartItems])

  useEffect(() => {
    if (!cartMessage) return undefined

    const timer = window.setTimeout(() => {
      setCartMessage('')
    }, 2600)

    return () => window.clearTimeout(timer)
  }, [cartMessage])

  // Check login state on app load from localStorage
  useEffect(() => {
    const email = localStorage.getItem('userEmail')
    const token = localStorage.getItem('access_token')
    if (email && token) {
      setUserEmail(email)
      setIsLoggedIn(true)
    }
  }, [])

  const handleLogin = (email) => {
    setUserEmail(email)
    setIsLoggedIn(true)
    localStorage.setItem('userEmail', email)
  }

  const handleLogout = () => {
    setUserEmail(null)
    setIsLoggedIn(false)
    localStorage.removeItem('userEmail')
    localStorage.removeItem('access_token')
  }

  const handleAddToCart = (product) => {
    const productId = product.id
    setCartMessage(`${product.title || product.name || 'Item'} added to cart.`)
    setCartItems((prevItems) => {
      const existingItem = prevItems.find((item) => item.id === productId)
      if (existingItem) {
        return prevItems.map((item) =>
          item.id === productId ? { ...item, quantity: item.quantity + 1 } : item
        )
      }

      return [
        ...prevItems,
        {
          id: productId,
          name: product.title || product.name || 'HomeDeco Product',
          price: Number(product.price || 0),
          currency: product.currency || 'JPY',
          quantity: 1,
          image: product.primary_image_url || product.image_url || product.image || null,
        },
      ]
    })
  }

  const handleUpdateCartQuantity = (id, quantity) => {
    setCartItems((prevItems) =>
      prevItems
        .map((item) => (item.id === id ? { ...item, quantity } : item))
        .filter((item) => item.quantity > 0)
    )
  }

  const handleRemoveCartItem = (id) => {
    setCartItems((prevItems) => prevItems.filter((item) => item.id !== id))
  }

  const cartItemCount = cartItems.reduce((sum, item) => sum + item.quantity, 0)

  return (
    <BrowserRouter>
      <Routes>
        {/* Layout wraps all shopping pages — header and footer stay constant */}
        <Route element={<Layout userEmail={userEmail} isLoggedIn={isLoggedIn} onLogout={handleLogout} cartItemCount={cartItemCount} />}>
          <Route index element={<Home onAddToCart={handleAddToCart} />} />
          <Route path="/category/:slug" element={<CategoryPage onAddToCart={handleAddToCart} />} />
          <Route path="/search" element={<SearchResults onAddToCart={handleAddToCart} />} />
          <Route
            path="/cart"
            element={(
              <CartPage
                cartItems={cartItems}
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
                onUpdateQuantity={handleUpdateCartQuantity}
                onRemoveItem={handleRemoveCartItem}
              />
            )}
          />
        </Route>

        {/* Auth pages — standalone, no shared layout */}
        <Route path="/login" element={<Login onLogin={handleLogin} />} />
        <Route path="/register" element={<Register />} />
      </Routes>

      {cartMessage && (
        <div className="hm010-cart-toast" role="status" aria-live="polite">
          {cartMessage}
        </div>
      )}
    </BrowserRouter>
  )
}
