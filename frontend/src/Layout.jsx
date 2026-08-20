import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import './pages/Home.css'
import { getSearchSuggestions, getWishlist } from './services/api'
import { setWishlistedIds, getWishlistCount } from './components/WishlistHeartButton'

function HeartIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M20.8 4.6c-1.9-1.8-4.9-1.7-6.7.2L12 7l-2.1-2.2C8.1 2.9 5.1 2.8 3.2 4.6 1.1 6.7 1.1 10 3.1 12l8.1 8.1c.4.4 1.1.4 1.5 0l8.1-8.1c2.1-2 2.1-5.3 0-7.4Z" />
    </svg>
  )
}

function CartIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3 4h2.4l2.2 10.6c.1.6.6 1 1.2 1h8.9c.6 0 1.1-.4 1.3-1l1.6-7.2H6.1" />
      <circle cx="9.2" cy="19.3" r="1.3" />
      <circle cx="17.4" cy="19.3" r="1.3" />
    </svg>
  )
}

function GlobeIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="8.5" />
      <path d="M3.5 12h17M12 3.5c2.2 2.4 3.2 5.3 3.2 8.5s-1 6.1-3.2 8.5M12 3.5C9.8 5.9 8.8 8.8 8.8 12s1 6.1 3.2 8.5" />
    </svg>
  )
}

function UserIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="8" r="4" />
      <path d="M4.5 20c1.2-4 4-6 7.5-6s6.3 2 7.5 6" />
    </svg>
  )
}

export default function Layout({ userEmail, isLoggedIn, onLogout, cartItemCount = 0 }) {
  const location = useLocation()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const hidePrimaryNav = location.pathname === '/mypage'
  const [searchInput, setSearchInput] = useState(searchParams.get('q') || '')
  const [showUserMenu, setShowUserMenu] = useState(false)
  const [headerVisible, setHeaderVisible] = useState(true)
  const [showSearchPanel, setShowSearchPanel] = useState(false)
  const [searchSuggestions, setSearchSuggestions] = useState([])
  const [searchHintIndex, setSearchHintIndex] = useState(0)
  const lastScrollYRef = useRef(0)
  const userMenuRef = useRef(null)
  const searchPanelRef = useRef(null)

  const aiSearchHints = [
    'Try: cozy japandi living room under 60000 jpy',
    'Try: space-saving bedroom ideas for studio apartment',
    'Try: warm minimalist decor with premium look',
    'Try: pet-friendly lounge setup with easy-clean fabrics',
  ]

  // Rotating promo messages for header ribbon (guests only)
  const promoMessages = [
    { icon: '🎁', text: 'Join Rewards & get', highlight: '¥500 OFF', suffix: 'your first order' },
    { icon: '🚚', text: 'Free shipping on orders over', highlight: '¥3,000', suffix: 'for members' },
    { icon: '🎡', text: 'Spin the wheel & win', highlight: 'up to 20% OFF', suffix: 'coupons' },
    { icon: '⭐', text: 'Exclusive member deals —', highlight: 'earn points', suffix: 'on every purchase' },
  ]
  const [promoIndex, setPromoIndex] = useState(0)
  const [wishlistCount, setWishlistCount] = useState(getWishlistCount())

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

  useEffect(() => {
    const onScroll = () => {
      const currentY = window.scrollY
      const delta = currentY - lastScrollYRef.current

      if (currentY <= 12) {
        setHeaderVisible(true)
        lastScrollYRef.current = currentY
        return
      }

      // Ignore tiny movements to avoid flicker while finger/trackpad settles.
      if (Math.abs(delta) < 8) return

      if (delta > 0 && currentY > 120) {
        setHeaderVisible(false)
      } else if (delta < 0) {
        setHeaderVisible(true)
      }

      lastScrollYRef.current = currentY
    }

    window.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      window.removeEventListener('scroll', onScroll)
    }
  }, [])

  useEffect(() => {
    setHeaderVisible(true)
    lastScrollYRef.current = 0
  }, [location.pathname])

  useEffect(() => {
    const timer = window.setInterval(() => {
      setSearchHintIndex((prev) => (prev + 1) % aiSearchHints.length)
    }, 4200)
    return () => window.clearInterval(timer)
  }, [])

  // Rotate promo messages every 4.5s
  useEffect(() => {
    if (isLoggedIn) return undefined
    const timer = window.setInterval(() => {
      setPromoIndex((prev) => (prev + 1) % promoMessages.length)
    }, 4500)
    return () => window.clearInterval(timer)
  }, [isLoggedIn, promoMessages.length])

  // Load wishlist count on mount and sync with global events
  useEffect(() => {
    const loadCount = async () => {
      try {
        const res = await getWishlist()
        const items = res?.data?.items || []
        setWishlistedIds(items.map((it) => it.product_id))
        setWishlistCount(items.length)
      } catch {
        // Silent - guest with no wishlist yet
      }
    }
    loadCount()

    const handleChange = (event) => {
      setWishlistCount(event?.detail?.count ?? getWishlistCount())
    }
    window.addEventListener('wishlist:changed', handleChange)
    window.addEventListener('focus', loadCount)
    return () => {
      window.removeEventListener('wishlist:changed', handleChange)
      window.removeEventListener('focus', loadCount)
    }
  }, [isLoggedIn])

  useEffect(() => {
    const query = searchInput.trim()
    if (query.length < 2) {
      setSearchSuggestions([])
      return undefined
    }

    const timer = window.setTimeout(() => {
      getSearchSuggestions(query, 6)
        .then((res) => setSearchSuggestions(res.data?.suggestions || []))
        .catch(() => setSearchSuggestions([]))
    }, 220)

    return () => window.clearTimeout(timer)
  }, [searchInput])

  useEffect(() => {
    const handleOutsideClick = (event) => {
      if (!searchPanelRef.current) return
      if (!searchPanelRef.current.contains(event.target)) {
        setShowSearchPanel(false)
      }
    }

    document.addEventListener('mousedown', handleOutsideClick)
    return () => document.removeEventListener('mousedown', handleOutsideClick)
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

  const handleSearchSuggestionPick = (value) => {
    setSearchInput(value)
    setShowSearchPanel(false)
    navigate(`/search?q=${encodeURIComponent(value)}`)
  }

  return (
    <div className="hm010-page">
      <header className={`hm010-header${headerVisible ? '' : ' hm010-header--hidden'}`} role="banner">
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
              <div className="hm010-logo" aria-hidden="true">
                <svg viewBox="0 0 64 64">
                  <path d="M12 30 32 14l20 16" />
                  <path d="M18 29v24h28V29" />
                  <path d="M29 53V37h9v16" />
                  <path d="M34 38h8v15" />
                </svg>
                <span>Infosys</span>
                <strong>Home Decor</strong>
              </div>
              <h1>HomeDeco</h1>
          </div>

          <div className="hm010-search-stack" ref={searchPanelRef}>
            <form className="hm010-search-wrap" onSubmit={handleSearchSubmit} role="search">
              <span className="hm010-search-orb" aria-hidden="true" />
              <input
                type="text"
                placeholder={aiSearchHints[searchHintIndex]}
                aria-label="Search products"
                value={searchInput}
                onFocus={() => setShowSearchPanel(true)}
                onChange={(e) => setSearchInput(e.target.value)}
              />
              <span className="hm010-search-ai-tag" aria-hidden="true">AI</span>
            </form>
            {showSearchPanel && (
              <div className="hm010-search-panel" role="listbox" aria-label="AI search suggestions">
                <p className="hm010-search-panel-title">AI Search Tips</p>
                <div className="hm010-search-tip-row">
                  {aiSearchHints.map((tip) => (
                    <button
                      type="button"
                      key={tip}
                      className="hm010-search-tip-chip"
                      onMouseDown={(event) => event.preventDefault()}
                      onClick={() => handleSearchSuggestionPick(tip.replace('Try: ', ''))}
                    >
                      {tip.replace('Try: ', '')}
                    </button>
                  ))}
                </div>
                {!!searchSuggestions.length && (
                  <>
                    <p className="hm010-search-panel-title">Suggested Queries</p>
                    <div className="hm010-search-suggestion-list">
                      {searchSuggestions.map((item) => (
                        <button
                          type="button"
                          key={item}
                          className="hm010-search-suggestion-item"
                          onMouseDown={(event) => event.preventDefault()}
                          onClick={() => handleSearchSuggestionPick(item)}
                        >
                          {item}
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
            )}
          </div>

          <div className="hm010-actions">
            <div className="hm010-action-icons" aria-label="Quick actions">
              <button
                type="button"
                className="hm010-icon-action"
                onClick={() => navigate('/wishlist')}
                aria-label="My Favorites"
              >
                <HeartIcon />
                {wishlistCount > 0 && <span className="hm010-cart-count">{wishlistCount}</span>}
              </button>
              <button type="button" className="hm010-icon-action" onClick={() => navigate('/cart')} aria-label="Cart">
                <CartIcon />
                {cartItemCount > 0 && <span className="hm010-cart-count">{cartItemCount}</span>}
              </button>
              <button type="button" className="hm010-icon-action" aria-label="Global">
                <GlobeIcon />
              </button>
              {isLoggedIn ? (
                <div ref={userMenuRef} className="hm010-user-menu-wrap">
                  <button
                    type="button"
                    className="hm010-icon-action"
                    onClick={() => setShowUserMenu((prev) => !prev)}
                    title="User profile"
                    aria-label="User profile"
                    aria-haspopup="menu"
                    aria-expanded={showUserMenu}
                  >
                    <UserIcon />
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
                <button type="button" className="hm010-icon-action" onClick={() => navigate('/login')} aria-label="Sign in or register">
                  <UserIcon />
                </button>
            )}
            </div>
          </div>
        </div>

        {!hidePrimaryNav && (
          <nav className="hm010-header-nav" aria-label="Primary navigation">
            <button type="button" className="hm010-category-menu" onClick={() => navigate('/')}>Products</button>
            <button type="button" onClick={() => navigate('/#todays-deals')}>Today's Deals</button>
            <button type="button">Offers</button>
            <button type="button" onClick={() => navigate('/help')}>Support</button>

            {/* Premium Guest Promo Strip — fills empty header space, converts guests */}
            {!isLoggedIn && (
              <div className="hm010-header-promo" role="region" aria-label="Membership offers">
                <div className="hm010-header-promo-track">
                  {promoMessages.map((msg, idx) => (
                    <div
                      key={idx}
                      className={`hm010-header-promo-item${idx === promoIndex ? ' hm010-header-promo-item--active' : ''}`}
                      aria-hidden={idx !== promoIndex}
                    >
                      <span className="hm010-header-promo-icon">{msg.icon}</span>
                      <span className="hm010-header-promo-text">
                        {msg.text}{' '}
                        <strong className="hm010-header-promo-highlight">{msg.highlight}</strong>{' '}
                        {msg.suffix}
                      </span>
                    </div>
                  ))}
                </div>
                <button
                  type="button"
                  className="hm010-header-promo-cta"
                  onClick={() => navigate('/login')}
                >
                  Join Now
                  <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M5 12h14M12 5l7 7-7 7" />
                  </svg>
                </button>
              </div>
            )}
          </nav>
        )}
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
