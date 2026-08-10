import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { THEMES, useTheme } from '../utils/ThemeContext'
import { generateAITheme, getLoyaltyMe, getMyCoupons } from '../services/api'

const accountItems = [
  {
    title: 'Personal Information',
    description: 'Change your email address, password, and delivery addresses.',
    icon: 'profile',
  },
  {
    title: 'Order History',
    description: 'Check the history of items you ordered in the past.',
    icon: 'orders',
  },
  {
    title: 'Points & Coupons',
    description: 'Review your points and coupon usage history.',
    icon: 'points',
  },
  {
    title: 'Favorite Items',
    description: 'View the items you have added to your favorites.',
    icon: 'favorites',
  },
  {
    title: 'AI Cost & Usage',
    description: 'View estimated Vertex AI Gemini usage and cost charts.',
    icon: 'ai',
  },
  {
    title: 'Contact Us',
    description: 'Get help or contact customer support here.',
    icon: 'contact',
  },
]

function AccountIcon({ type }) {
  const commonProps = {
    width: '30',
    height: '30',
    viewBox: '0 0 32 32',
    fill: 'none',
    xmlns: 'http://www.w3.org/2000/svg',
    'aria-hidden': 'true',
  }

  if (type === 'profile') {
    return (
      <svg {...commonProps}>
        <path d="M10 27v-3.5c0-2.8 2.4-5 6-5s6 2.2 6 5V27" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="16" cy="11" r="4.5" stroke="currentColor" strokeWidth="2.4" />
        <path d="M23.5 7.5l1.4 1.4 3.1-3.3" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }

  if (type === 'orders') {
    return (
      <svg {...commonProps}>
        <path d="M8 8h16v18H8z" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round" />
        <path d="M12 6h8l2 2H10l2-2zM12 13h8M12 18h6" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }

  if (type === 'points') {
    return (
      <svg {...commonProps}>
        <circle cx="16" cy="16" r="10" stroke="currentColor" strokeWidth="2.4" />
        <path d="M12 19.5h5.2a3.4 3.4 0 0 0 0-6.8H12V23" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }

  if (type === 'favorites') {
    return (
      <svg {...commonProps}>
        <path d="M16 25s-9-5.3-9-12.1A5.1 5.1 0 0 1 16 9a5.1 5.1 0 0 1 9 3.9C25 19.7 16 25 16 25z" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }

  if (type === 'ai') {
    return (
      <svg {...commonProps}>
        <path d="M6 24l6-14 6 14M8.5 20h7" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M20 8l1.5 3 3 1.5-3 1.5L20 17l-1.5-3-3-1.5 3-1.5L20 8z" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }

  return (
    <svg {...commonProps}>
      <path d="M9 17v-2a7 7 0 0 1 14 0v2" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M8 17h4v7H8a3 3 0 0 1-3-3v-1a3 3 0 0 1 3-3zM20 17h4a3 3 0 0 1 3 3v1a3 3 0 0 1-3 3h-4v-7z" stroke="currentColor" strokeWidth="2.4" strokeLinejoin="round" />
      <path d="M20 26h-4" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  )
}

export default function MyPage({ userEmail }) {
  const navigate = useNavigate()
  const { themeId, setThemeId, setCustomTheme, aiThemeName } = useTheme()
  const [aiInput, setAiInput] = useState('')
  const [aiLoading, setAiLoading] = useState(false)
  const [aiStatus, setAiStatus] = useState({ type: '', msg: '' })
  const [loyaltySummary, setLoyaltySummary] = useState(null)
  const [couponCount, setCouponCount] = useState(0)

  useEffect(() => {
    let isMounted = true

    getLoyaltyMe()
      .then((res) => {
        if (!isMounted) return
        setLoyaltySummary(res?.data || null)
      })
      .catch(() => {
        if (!isMounted) return
        setLoyaltySummary(null)
      })

    getMyCoupons('ISSUED')
      .then((res) => {
        if (!isMounted) return
        const items = Array.isArray(res?.data?.items) ? res.data.items : []
        setCouponCount(items.length)
      })
      .catch(() => {
        if (!isMounted) return
        setCouponCount(0)
      })

    return () => {
      isMounted = false
    }
  }, [])

  const handleGenerateTheme = async () => {
    const desc = aiInput.trim()
    if (!desc || aiLoading) return
    setAiLoading(true)
    setAiStatus({ type: '', msg: '' })
    try {
      const res = await generateAITheme(desc)
      const { palette, theme_name, source } = res.data
      if (!palette || Object.keys(palette).length === 0) throw new Error('Empty palette')
      setCustomTheme(palette, theme_name)
      const label = source === 'gemini' ? '✨ Gemini AI' : '🔄 Smart defaults'
      setAiStatus({ type: 'ok', msg: `"${theme_name}" applied via ${label}` })
    } catch {
      setAiStatus({ type: 'err', msg: 'Could not generate theme. Please try again.' })
    } finally {
      setAiLoading(false)
    }
  }

  return (
    <main style={{ backgroundColor: '#fff', minHeight: 'calc(100vh - 150px)', padding: '28px 20px 56px' }}>
      <section style={{ maxWidth: '900px', margin: '0 auto' }}>
        <h1 style={{ margin: '0 0 14px', color: '#111', fontSize: '28px', lineHeight: 1.2 }}>Your Account</h1>
        {userEmail && (
          <p style={{ margin: '0 0 18px', color: '#565959', fontSize: '14px' }}>{userEmail}</p>
        )}

        <div style={{
          marginBottom: '18px',
          padding: '14px 16px',
          borderRadius: '10px',
          border: '1px solid #d5d9d9',
          backgroundColor: '#fff',
          display: 'flex',
          gap: '18px',
          flexWrap: 'wrap',
        }}>
          <p style={{ margin: 0, color: '#111', fontWeight: 600 }}>
            Loyalty tier: <span style={{ color: '#0058a3' }}>{loyaltySummary?.tier || 'SILVER'}</span>
          </p>
          <p style={{ margin: 0, color: '#111', fontWeight: 600 }}>
            Available points: <span style={{ color: '#0058a3' }}>{(loyaltySummary?.current_points ?? 0).toLocaleString()} pt</span>
          </p>
          <p style={{ margin: 0, color: '#111', fontWeight: 600 }}>
            Active coupons: <span style={{ color: '#0058a3' }}>{couponCount}</span>
          </p>
        </div>

        {/* THEME PICKER */}
        <div style={{
          marginBottom: '28px',
          padding: '20px 22px',
          borderRadius: '12px',
          border: '1px solid #d5d9d9',
          background: 'linear-gradient(135deg, #f8fbff 0%, #eef5ff 100%)',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '14px' }}>
            <span style={{ fontSize: '22px' }}>🎨</span>
            <span style={{ fontSize: '17px', fontWeight: 600, color: '#111' }}>Appearance</span>
            <span style={{
              marginLeft: 'auto',
              fontSize: '12px',
              fontWeight: 700,
              padding: '3px 10px',
              borderRadius: '999px',
              background: 'linear-gradient(120deg,#e8f0fb,#d5e5ff)',
              color: '#0058a3',
              border: '1px solid rgba(0,88,163,0.2)',
            }}>AI Themes</span>
          </div>
          <p style={{ margin: '0 0 14px', fontSize: '13px', color: '#565959', lineHeight: 1.4 }}>
            Choose a theme to personalize your shopping experience.
          </p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '10px' }}>
            {THEMES.map((theme) => (
              <button
                key={theme.id}
                type="button"
                onClick={() => setThemeId(theme.id)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '7px',
                  padding: '9px 16px',
                  borderRadius: '999px',
                  border: themeId === theme.id ? '2px solid #0058a3' : '1.5px solid #d5d9d9',
                  background: themeId === theme.id ? 'linear-gradient(120deg,#e8f0fb,#cfe0ff)' : '#fff',
                  fontWeight: themeId === theme.id ? 700 : 400,
                  fontSize: '13px',
                  color: '#111',
                  cursor: 'pointer',
                  boxShadow: themeId === theme.id ? '0 4px 12px rgba(0,88,163,0.18)' : '0 1px 4px rgba(0,0,0,0.06)',
                  transition: 'all 150ms ease',
                }}
              >
                <span style={{ fontSize: '18px', lineHeight: 1 }}>{theme.emoji}</span>
                {theme.label}
                {themeId === theme.id && (
                  <span style={{ marginLeft: '4px', color: '#0058a3' }}>✓</span>
                )}
              </button>
            ))}
            {themeId === 'ai_custom' && aiThemeName && (
              <button
                key="ai_custom"
                type="button"
                disabled
                style={{
                  display: 'flex', alignItems: 'center', gap: '7px',
                  padding: '9px 16px', borderRadius: '999px',
                  border: '2px solid #7c3aed',
                  background: 'linear-gradient(120deg,#f3e8ff,#ede0ff)',
                  fontWeight: 700, fontSize: '13px', color: '#4c1d95',
                  boxShadow: '0 4px 12px rgba(124,58,237,0.2)',
                }}
              >
                <span style={{ fontSize: '18px', lineHeight: 1 }}>✨</span>
                {aiThemeName}
                <span style={{ marginLeft: '4px', color: '#7c3aed' }}>✓</span>
              </button>
            )}
          </div>

          {/* AI GENERATOR */}
          <div style={{ marginTop: '16px', borderTop: '1px solid rgba(0,88,163,0.1)', paddingTop: '16px' }}>
            <p style={{ margin: '0 0 10px', fontSize: '13px', fontWeight: 600, color: '#334' }}>
              ✨ Generate a custom theme with Gemini AI
            </p>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <input
                type="text"
                value={aiInput}
                onChange={(e) => setAiInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') handleGenerateTheme() }}
                placeholder='Try "FIFA World Cup", "Diwali", "Sakura Season"...'
                style={{
                  flex: 1, minWidth: '180px',
                  padding: '9px 14px', borderRadius: '999px',
                  border: '1.5px solid rgba(0,88,163,0.22)',
                  fontSize: '13px', outline: 'none', background: '#f8fbff',
                }}
              />
              <button
                type="button"
                onClick={handleGenerateTheme}
                disabled={aiLoading || !aiInput.trim()}
                style={{
                  padding: '9px 20px', borderRadius: '999px', border: 'none',
                  background: aiLoading ? '#999' : 'linear-gradient(120deg,#7c3aed,#0058a3)',
                  color: '#fff', fontWeight: 700, fontSize: '13px',
                  cursor: aiLoading ? 'wait' : 'pointer', whiteSpace: 'nowrap',
                  boxShadow: '0 4px 14px rgba(124,58,237,0.3)',
                  transition: 'opacity 150ms ease',
                  opacity: (!aiInput.trim() && !aiLoading) ? 0.6 : 1,
                }}
              >
                {aiLoading ? '⏳ Generating...' : '✨ Generate with Gemini'}
              </button>
            </div>
            {aiStatus.msg && (
              <p style={{
                margin: '8px 0 0',
                fontSize: '12px',
                fontWeight: 600,
                color: aiStatus.type === 'ok' ? '#1a7340' : '#b71c1c',
              }}>
                {aiStatus.msg}
              </p>
            )}
          </div>
        </div>

        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
          gap: '16px 18px',
        }}>
          {accountItems.map((item) => (
            <button
              key={item.title}
              type="button"
              onClick={() => {
                if (item.title === 'Personal Information') navigate('/mypage/personal-information')
                else if (item.title === 'Order History') navigate('/mypage/order-history')
                else if (item.title === 'Points & Coupons') navigate('/mypage/points-coupons')
                else if (item.title === 'Contact Us') navigate('/help')
                else if (item.title === 'AI Cost & Usage') navigate('/mypage/ai-cost')
              }}
              style={{
                minHeight: '92px',
                display: 'grid',
                gridTemplateColumns: '54px 1fr auto',
                alignItems: 'center',
                gap: '14px',
                padding: '16px',
                border: '1px solid #d5d9d9',
                borderRadius: '8px',
                backgroundColor: '#fff',
                cursor: 'pointer',
                color: '#111',
                textAlign: 'left',
              }}
            >
              <span style={{
                width: '52px',
                height: '52px',
                borderRadius: '50%',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                backgroundColor: '#c7eef2',
                color: '#0058a3',
              }}>
                <AccountIcon type={item.icon} />
              </span>
              <span>
                <span style={{ display: 'block', marginBottom: '4px', fontSize: '17px', fontWeight: 500 }}>
                  {item.title}
                </span>
                <span style={{ display: 'block', color: '#565959', fontSize: '14px', lineHeight: 1.35 }}>
                  {item.description}
                </span>
              </span>
              <span style={{ color: '#111', fontSize: '28px', lineHeight: 1 }} aria-hidden="true">&rsaquo;</span>
            </button>
          ))}
        </div>
      </section>
    </main>
  )
}