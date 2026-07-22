import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'

const ORDERS_STORAGE_KEY = 'order_history'

const formatPrice = (price, currency = 'JPY') => new Intl.NumberFormat('ja-JP', {
  style: 'currency',
  currency,
  maximumFractionDigits: 0,
}).format(price || 0)

const formatDate = (iso) => {
  try {
    return new Date(iso).toLocaleDateString('en-US', {
      year: 'numeric', month: 'long', day: 'numeric',
    })
  } catch {
    return iso
  }
}

export default function OrderHistoryPage() {
  const navigate = useNavigate()
  const [orders, setOrders] = useState([])

  useEffect(() => {
    try {
      const raw = localStorage.getItem(ORDERS_STORAGE_KEY)
      const parsed = raw ? JSON.parse(raw) : []
      setOrders(Array.isArray(parsed) ? parsed : [])
    } catch {
      setOrders([])
    }
  }, [])

  return (
    <main style={{ backgroundColor: '#fff', minHeight: 'calc(100vh - 150px)', padding: '28px 20px 56px' }}>
      <section style={{ maxWidth: '900px', margin: '0 auto' }}>
        <button
          type="button"
          onClick={() => navigate('/mypage')}
          style={{
            background: 'none', border: 'none', color: '#0058a3',
            fontSize: '14px', cursor: 'pointer', padding: 0, marginBottom: '12px',
          }}
        >
          &lsaquo; Back to Your Account
        </button>

        <h1 style={{ margin: '0 0 6px', color: '#111', fontSize: '28px', lineHeight: 1.2 }}>Order History</h1>
        <p style={{ margin: '0 0 24px', color: '#565959', fontSize: '14px' }}>
          Check the history of items you ordered in the past.
        </p>

        {orders.length === 0 ? (
          <div style={{
            padding: '48px 24px', textAlign: 'center',
            border: '1px solid #d5d9d9', borderRadius: '12px', backgroundColor: '#fafafa',
          }}>
            <p style={{ margin: '0 0 6px', fontSize: '18px', fontWeight: 600, color: '#111' }}>
              You have no orders yet
            </p>
            <p style={{ margin: '0 0 18px', fontSize: '14px', color: '#565959' }}>
              Items you purchase will appear here.
            </p>
            <button
              type="button"
              onClick={() => navigate('/')}
              style={{
                padding: '10px 22px', borderRadius: '999px', border: 'none',
                background: '#0058a3', color: '#fff', fontWeight: 700,
                fontSize: '14px', cursor: 'pointer',
              }}
            >
              Start shopping
            </button>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
            {orders.map((order) => (
              <div
                key={order.orderId}
                style={{
                  border: '1px solid #d5d9d9', borderRadius: '10px',
                  overflow: 'hidden', backgroundColor: '#fff',
                }}
              >
                <div style={{
                  display: 'flex', flexWrap: 'wrap', gap: '16px', alignItems: 'center',
                  padding: '14px 18px', backgroundColor: '#f0f2f2', borderBottom: '1px solid #d5d9d9',
                }}>
                  <div>
                    <div style={{ fontSize: '11px', color: '#565959', textTransform: 'uppercase', letterSpacing: '0.4px' }}>Order placed</div>
                    <div style={{ fontSize: '14px', color: '#111' }}>{formatDate(order.date)}</div>
                  </div>
                  <div>
                    <div style={{ fontSize: '11px', color: '#565959', textTransform: 'uppercase', letterSpacing: '0.4px' }}>Total</div>
                    <div style={{ fontSize: '14px', color: '#111', fontWeight: 600 }}>
                      {formatPrice(order.orderTotal, order.currency)}
                    </div>
                  </div>
                  <div style={{ marginLeft: 'auto' }}>
                    <div style={{ fontSize: '11px', color: '#565959', textTransform: 'uppercase', letterSpacing: '0.4px' }}>Order #</div>
                    <div style={{ fontSize: '14px', color: '#111' }}>{order.orderId}</div>
                  </div>
                </div>

                <div style={{ padding: '16px 18px', display: 'flex', flexDirection: 'column', gap: '14px' }}>
                  {(order.items || []).map((item, idx) => (
                    <div key={`${order.orderId}-${idx}`} style={{ display: 'flex', gap: '14px', alignItems: 'center' }}>
                      <div style={{
                        width: '64px', height: '64px', borderRadius: '8px',
                        backgroundColor: '#f7f7f7', flexShrink: 0, overflow: 'hidden',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                      }}>
                        {item.image
                          ? <img src={item.image} alt={item.name} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
                          : <span style={{ fontSize: '22px' }}>🛍️</span>}
                      </div>
                      <div style={{ flex: 1, minWidth: 0 }}>
                        <div style={{ fontSize: '15px', color: '#111', marginBottom: '2px' }}>{item.name}</div>
                        <div style={{ fontSize: '13px', color: '#565959' }}>
                          Sold by {item.sellerName || 'HomeDeco'} · Qty: {item.quantity}
                        </div>
                      </div>
                      <div style={{ fontSize: '15px', color: '#111', fontWeight: 600, whiteSpace: 'nowrap' }}>
                        {formatPrice(item.price * item.quantity, item.currency || order.currency)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </main>
  )
}
