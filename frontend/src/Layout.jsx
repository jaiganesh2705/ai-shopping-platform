import { useEffect, useRef, useState } from 'react'
import { Outlet, useNavigate, useSearchParams } from 'react-router-dom'
import './pages/Home.css'

export default function Layout({ userEmail, isLoggedIn, onLogout, cartItemCount = 0 }) {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [searchInput, setSearchInput] = useState(searchParams.get('q') || '')
  const [showUserMenu, setShowUserMenu] = useState(false)
  const userMenuRef = useRef(null)

  // Keep input in sync when URL q param changes (e.g. browser back/forward)
  useEffect(() => {
    setSearchInput(searchParams.get('q') || '')
  }, [searchParams])

  useEffect(() => {
    const handleOutsideClick = (event) => {
      if (!userMenuRef.current) return
      if (!userMenuRef.current.contains(event.target)) {
        setShowUserMenu(false)
      }
    }

    document.addEventListener('mousedown', handleOutsideClick)
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick)
    }
  }, [])

  const handleSignOut = () => {
    setShowUserMenu(false)
    onLogout()
    navigate('/')
  }

  const handleAccountClick = () => {
    setShowUserMenu(false)
    navigate('/mypage')
  }

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    const q = searchInput.trim()
    if (q) {
      navigate(`/search?q=${encodeURIComponent(q)}`)
    }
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
            <span className="hm010-search-orb" aria-hidden="true" />
            <input
              type="text"
              placeholder="Search products, rooms and ideas"
              aria-label="Search products"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
            <span className="hm010-search-ai-tag" aria-hidden="true">AI</span>
          </form>

          <div className="hm010-actions">
            <button type="button">Wish List</button>
            <button type="button" onClick={() => navigate('/cart')}>
              Cart{cartItemCount > 0 ? ` (${cartItemCount})` : ''}
            </button>
            <button type="button">Global</button>
            {isLoggedIn ? (
              <div 
                ref={userMenuRef}
                style={{ position: 'relative' }}
              >
                <button 
                  type="button"
                  style={{ 
                    width: '44px',
                    height: '44px',
                    borderRadius: '50%',
                    backgroundColor: '#0058a3',
                    border: 'none',
                    cursor: 'pointer',
                    color: 'white',
                    fontSize: '20px',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    boxShadow: '0 2px 8px rgba(0, 88, 163, 0.2)',
                    transition: 'all 0.2s ease'
                  }}
                  onClick={() => setShowUserMenu((prev) => !prev)}
                  title="User profile"
                  aria-label="User profile"
                  aria-haspopup="menu"
                  aria-expanded={showUserMenu}
                >
                  👤
                </button>
                {showUserMenu && (
                  <div
                    style={{
                      position: 'absolute',
                      top: '100%',
                      right: 0,
                      marginTop: '8px',
                      backgroundColor: 'white',
                      border: '1px solid #ddd',
                      borderRadius: '8px',
                      boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                      zIndex: 1000,
                      minWidth: '250px',
                      overflow: 'hidden'
                    }}
                  >
                    <button
                      type="button"
                      onClick={handleAccountClick}
                      style={{
                      padding: '12px 16px',
                      borderBottom: '1px solid #eee',
                      borderTop: 'none',
                      borderLeft: 'none',
                      borderRight: 'none',
                      borderRadius: 0,
                      width: '100%',
                      backgroundColor: '#fff',
                      cursor: 'pointer',
                      fontSize: '14px',
                      color: '#333',
                      textAlign: 'left'
                    }}>
                      <div style={{ fontWeight: '500', marginBottom: '4px' }}>Account</div>
                      <div style={{ color: '#666', fontSize: '13px', wordBreak: 'break-all' }}>{userEmail}</div>
                    </button>
                    <button
                      type="button"
                      onClick={handleSignOut}
                      style={{
                        width: '100%',
                        padding: '12px 16px',
                        backgroundColor: '#f5f5f5',
                        border: 'none',
                        cursor: 'pointer',
                        textAlign: 'left',
                        fontSize: '14px',
                        color: '#d32f2f',
                        fontWeight: '500',
                        transition: 'background-color 0.2s ease'
                      }}
                      onMouseEnter={(e) => e.target.style.backgroundColor = '#efefef'}
                      onMouseLeave={(e) => e.target.style.backgroundColor = '#f5f5f5'}
                    >
                      Sign out
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <>
                <button type="button" onClick={() => navigate('/login')}>Sign in/Register</button>
              </>
            )}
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
