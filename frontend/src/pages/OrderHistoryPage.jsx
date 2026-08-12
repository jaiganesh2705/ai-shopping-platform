import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getOrderHistory, refreshProductImages } from '../services/api'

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

  const pillButtonBase = {
    border: '1px solid #c8d0d0',
    backgroundColor: '#fff',
    borderRadius: '999px',
    height: '34px',
    padding: '0 14px',
    fontSize: '14px',
    fontWeight: 600,
    color: '#111',
    cursor: 'pointer',
    whiteSpace: 'nowrap',
  }

  const handleBuyAgain = (item) => {
    navigate(`/search?q=${encodeURIComponent(item?.name || '')}`)
  }

  const handleViewProduct = (item) => {
    navigate(`/search?q=${encodeURIComponent(item?.name || '')}`)
  }

  const handleTrackOrder = (orderId) => {
    window.alert(`注文番号 ${orderId} の配送状況は現在確認準備中です。`)
  }

  const handleWriteReview = (item) => {
    window.alert(`「${item?.name || '商品'}」のレビュー機能は現在準備中です。`)
  }

  useEffect(() => {
    const load = async () => {
      try {
        // Fetch orders from CloudSQL via checkout-service API
        const res = await getOrderHistory()
        const apiOrders = (res?.data?.orders || []).map(order => ({
          orderId: order.order_id,
          date: order.placed_at,
          currency: order.currency,
          orderTotal: order.order_total,
          items: (order.items || []).map(item => ({
            productId: item.product_id,
            name: item.name,
            image: item.image,
            price: item.unit_price,
            quantity: item.quantity,
            currency: item.currency || order.currency,
            sellerName: item.seller_name,
          }))
        }))

        if (apiOrders.length > 0) {
          setOrders(apiOrders)
          // Re-hydrate signed image URLs
          const productIds = [...new Set(
            apiOrders.flatMap(o => (o.items || []).map(i => Number(i.productId)).filter(id => Number.isInteger(id) && id > 0))
          )]
          if (productIds.length > 0) {
            const imgRes = await refreshProductImages(productIds)
            const freshByPid = new Map()
            for (const row of imgRes?.data?.items || []) {
              if (row?.product_id && row?.image_url) freshByPid.set(Number(row.product_id), row.image_url)
            }
            if (freshByPid.size > 0) {
              setOrders(apiOrders.map(order => ({
                ...order,
                items: (order.items || []).map(item => {
                  const fresh = freshByPid.get(Number(item.productId))
                  return fresh ? { ...item, image: fresh } : item
                })
              })))
            }
          }
          return
        }
      } catch {
        // API unavailable — fall through to localStorage
      }

      // Fallback: legacy localStorage orders (for guest users or when API is down)
      try {
        const raw = localStorage.getItem(ORDERS_STORAGE_KEY)
        const parsed = raw ? JSON.parse(raw) : []
        setOrders(Array.isArray(parsed) ? parsed : [])
      } catch {
        setOrders([])
      }
    }
    load()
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
                    <div key={`${order.orderId}-${idx}`} style={{ display: 'flex', gap: '16px', alignItems: 'flex-start', justifyContent: 'space-between' }}>
                      <div style={{ display: 'flex', gap: '14px', alignItems: 'flex-start', flex: 1, minWidth: 0 }}>
                        <div style={{
                          width: '64px', height: '64px', borderRadius: '8px',
                          backgroundColor: '#f7f7f7', flexShrink: 0, overflow: 'hidden',
                          display: 'flex', alignItems: 'center', justifyContent: 'center',
                        }}>
                          {item.image
                            ? <img src={item.image} alt={item.name} style={{ width: '100%', height: '100%', objectFit: 'cover' }} onError={e => { e.currentTarget.style.display = 'none'; e.currentTarget.nextSibling.style.display = 'flex' }} />
                            : null}
                          <span style={{ fontSize: '22px', display: item.image ? 'none' : 'flex' }}>🛍️</span>
                        </div>
                        <div style={{ flex: 1, minWidth: 0 }}>
                          <div style={{ fontSize: '15px', color: '#111', marginBottom: '2px' }}>{item.name}</div>
                          <div style={{ fontSize: '13px', color: '#565959' }}>
                            Sold by {item.sellerName || 'HomeDeco'} · Qty: {item.quantity}
                          </div>
                          <div style={{ fontSize: '15px', color: '#111', fontWeight: 600, whiteSpace: 'nowrap', marginTop: '6px' }}>
                            {formatPrice(item.price * item.quantity, item.currency || order.currency)}
                          </div>
                          <div style={{ display: 'flex', gap: '8px', marginTop: '10px', flexWrap: 'wrap' }}>
                            <button
                              type="button"
                              onClick={() => handleBuyAgain(item)}
                              style={{
                                ...pillButtonBase,
                                backgroundColor: '#ffd814',
                                borderColor: '#f0c14b',
                              }}
                            >
                              Buy again
                            </button>
                            <button
                              type="button"
                              onClick={() => handleViewProduct(item)}
                              style={pillButtonBase}
                            >
                              View product
                            </button>
                          </div>
                        </div>
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', minWidth: '220px' }}>
                        <button
                          type="button"
                          onClick={() => handleTrackOrder(order.orderId)}
                          style={pillButtonBase}
                        >
                          Check delivery status
                        </button>
                        <button
                          type="button"
                          onClick={() => handleWriteReview(item)}
                          style={pillButtonBase}
                        >
                          Write a product review
                        </button>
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
