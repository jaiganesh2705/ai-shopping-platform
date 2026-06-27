import { useEffect, useState } from 'react'
import { Outlet, useNavigate, useSearchParams } from 'react-router-dom'
import './pages/Home.css'

export default function Layout() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [searchInput, setSearchInput] = useState(searchParams.get('q') || '')

  // Keep input in sync when URL q param changes (e.g. browser back/forward)
  useEffect(() => {
    setSearchInput(searchParams.get('q') || '')
  }, [searchParams])

  const handleLogout = () => {
    localStorage.removeItem('access_token')
    navigate('/login')
  }

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    const q = searchInput.trim()
    navigate(q ? `/?q=${encodeURIComponent(q)}` : '/')
  }

  return (
    <div className="hm010-page">
      <header className="hm010-header" role="banner">
        <div className="hm010-header-strip">
          <span>Home furnishing for every room</span>
          <span>Store locator</span>
        </div>

        <div className="hm010-header-main">
          <div
            className="hm010-brand-wrap"
            style={{ cursor: 'pointer' }}
            role="link"
            tabIndex={0}
            onClick={() => navigate('/')}
            onKeyDown={(e) => { if (e.key === 'Enter') navigate('/') }}
            aria-label="Go to home"
          >
            <div className="hm010-logo" aria-hidden="true">HD</div>
            <h1>HOME DECO</h1>
          </div>

          <form className="hm010-search-wrap" onSubmit={handleSearchSubmit} role="search">
            <input
              type="text"
              placeholder="Search products, rooms and ideas"
              aria-label="Search products"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
          </form>

          <div className="hm010-actions">
            <button type="button">Wish List</button>
            <button type="button">Cart</button>
            <button type="button">Global</button>
            <button type="button" onClick={() => navigate('/login')}>Sign in/Register</button>
            <button type="button" onClick={handleLogout}>Sign out</button>
          </div>
        </div>

        <nav className="hm010-header-nav" aria-label="Primary navigation">
          <button type="button" className="hm010-category-menu" onClick={() => navigate('/')}>Products</button>
          <button type="button">Rooms</button>
          <button type="button">New at HomeDeco</button>
          <button type="button">Offers</button>
          <button type="button">Support</button>
        </nav>
      </header>

      {/* Each page renders here — header and footer stay constant */}
      <Outlet />

      <footer className="hm010-footer">
        <div className="hm010-footer-columns">
          <div>
            <h3>Shopping at HomeDeco</h3>
            <p>Member offers</p>
            <p>Delivery and assembly</p>
            <p>Track your order</p>
            <p>Returns and exchanges</p>
          </div>
          <div>
            <h3>Customer support</h3>
            <p>Contact us</p>
            <p>FAQ</p>
            <p>Product recalls</p>
            <p>Accessibility</p>
          </div>
          <div>
            <h3>About us</h3>
            <p>Our values</p>
            <p>Sustainability</p>
            <p>Careers</p>
            <p>Newsroom</p>
          </div>
          <div>
            <h3>Services</h3>
            <p>Kitchen planning</p>
            <p>Business solutions</p>
            <p>Gift cards</p>
            <p>Contact Us</p>
          </div>
        </div>
        <p className="hm010-legal">Copyright 2026 HomeDeco. All rights reserved.</p>
      </footer>
    </div>
  )
}
