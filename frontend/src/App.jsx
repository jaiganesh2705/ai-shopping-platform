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

export default function App() {
  const [userEmail, setUserEmail] = useState(null)
  const [isLoggedIn, setIsLoggedIn] = useState(false)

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

  return (
    <BrowserRouter>
      <Routes>
        {/* Layout wraps all shopping pages — header and footer stay constant */}
        <Route element={<Layout userEmail={userEmail} isLoggedIn={isLoggedIn} onLogout={handleLogout} />}>
          <Route index element={<Home />} />
          <Route path="/category/:slug" element={<CategoryPage />} />
          <Route path="/search" element={<SearchResults />} />
          <Route path="/cart" element={<CartPage />} />
          <Route path="/checkout" element={<CheckoutPage />} />
        </Route>

        {/* Auth pages — standalone, no shared layout */}
        <Route path="/login" element={<Login onLogin={handleLogin} />} />
        <Route path="/register" element={<Register />} />
      </Routes>
    </BrowserRouter>
  )
}
