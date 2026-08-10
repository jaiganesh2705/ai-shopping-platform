import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getLoyaltyLedger, getLoyaltyMe, getMyCoupons } from '../services/api'

const formatDate = (iso) => {
  if (!iso) return '-'
  const parsed = Date.parse(iso)
  if (!Number.isFinite(parsed)) return '-'
  return new Date(parsed).toLocaleDateString('en-CA')
}

export default function PointsCouponsPage() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [summary, setSummary] = useState(null)
  const [coupons, setCoupons] = useState([])
  const [ledger, setLedger] = useState([])

  useEffect(() => {
    let isMounted = true

    const load = async () => {
      setLoading(true)
      setError('')
      try {
        const [summaryRes, couponsRes, ledgerRes] = await Promise.all([
          getLoyaltyMe(),
          getMyCoupons('ISSUED'),
          getLoyaltyLedger(20, 0),
        ])

        if (!isMounted) return
        setSummary(summaryRes?.data || null)
        setCoupons(Array.isArray(couponsRes?.data?.items) ? couponsRes.data.items : [])
        setLedger(Array.isArray(ledgerRes?.data?.items) ? ledgerRes.data.items : [])
      } catch {
        if (!isMounted) return
        setError('Could not load points and coupon details right now.')
      } finally {
        if (isMounted) setLoading(false)
      }
    }

    load()
    return () => {
      isMounted = false
    }
  }, [])

  const benefits = useMemo(() => {
    const list = Array.isArray(summary?.benefits) ? summary.benefits : []
    return list.length ? list : ['base_earn']
  }, [summary])

  return (
    <main style={{ backgroundColor: '#fff', minHeight: 'calc(100vh - 150px)', padding: '28px 20px 56px' }}>
      <section style={{ maxWidth: '960px', margin: '0 auto', display: 'grid', gap: '16px' }}>
        <button
          type="button"
          onClick={() => navigate('/mypage')}
          style={{
            justifySelf: 'start',
            border: '1px solid #d5d9d9',
            background: '#fff',
            borderRadius: '999px',
            padding: '8px 14px',
            fontSize: '13px',
            cursor: 'pointer',
          }}
        >
          Back to My Page
        </button>

        <header>
          <h1 style={{ margin: '0 0 6px', fontSize: '28px', color: '#111' }}>Points & Coupons</h1>
          <p style={{ margin: 0, fontSize: '14px', color: '#565959' }}>
            Track your loyalty balance, active coupons, and recent point activity.
          </p>
        </header>

        {error && (
          <div style={{ border: '1px solid #f0c4c4', backgroundColor: '#fff4f4', color: '#b12704', padding: '12px 14px', borderRadius: '8px', fontSize: '13px' }}>
            {error}
          </div>
        )}

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '12px' }}>
          <article style={{ border: '1px solid #d5d9d9', borderRadius: '10px', padding: '14px' }}>
            <p style={{ margin: 0, color: '#565959', fontSize: '12px' }}>Current points</p>
            <h2 style={{ margin: '6px 0 0', color: '#0058a3', fontSize: '24px' }}>{summary?.current_points?.toLocaleString?.() ?? 0} pt</h2>
          </article>
          <article style={{ border: '1px solid #d5d9d9', borderRadius: '10px', padding: '14px' }}>
            <p style={{ margin: 0, color: '#565959', fontSize: '12px' }}>Lifetime points</p>
            <h2 style={{ margin: '6px 0 0', color: '#111', fontSize: '24px' }}>{summary?.lifetime_points?.toLocaleString?.() ?? 0}</h2>
          </article>
          <article style={{ border: '1px solid #d5d9d9', borderRadius: '10px', padding: '14px' }}>
            <p style={{ margin: 0, color: '#565959', fontSize: '12px' }}>Tier</p>
            <h2 style={{ margin: '6px 0 0', color: '#111', fontSize: '24px' }}>{summary?.tier || 'SILVER'}</h2>
            <p style={{ margin: '8px 0 0', color: '#565959', fontSize: '12px' }}>
              {summary?.next_tier
                ? `${summary.points_to_next_tier || 0} pt to ${summary.next_tier}`
                : 'Top tier reached'}
            </p>
          </article>
          <article style={{ border: '1px solid #d5d9d9', borderRadius: '10px', padding: '14px' }}>
            <p style={{ margin: 0, color: '#565959', fontSize: '12px' }}>Active coupons</p>
            <h2 style={{ margin: '6px 0 0', color: '#111', fontSize: '24px' }}>{coupons.length}</h2>
          </article>
        </div>

        <section style={{ border: '1px solid #d5d9d9', borderRadius: '10px', padding: '16px' }}>
          <h3 style={{ margin: 0, fontSize: '18px', color: '#111' }}>Loyalty benefits</h3>
          <div style={{ marginTop: '10px', display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {benefits.map((benefit) => (
              <span key={benefit} style={{ fontSize: '12px', border: '1px solid #d5d9d9', borderRadius: '999px', padding: '4px 10px', backgroundColor: '#f7f8fa', color: '#334' }}>
                {benefit}
              </span>
            ))}
          </div>
        </section>

        <section style={{ border: '1px solid #d5d9d9', borderRadius: '10px', overflow: 'hidden' }}>
          <div style={{ padding: '14px 16px', borderBottom: '1px solid #d5d9d9', backgroundColor: '#f8f9fb' }}>
            <h3 style={{ margin: 0, fontSize: '18px', color: '#111' }}>Coupon wallet</h3>
          </div>

          {loading ? (
            <p style={{ margin: 0, padding: '16px', color: '#565959', fontSize: '13px' }}>Loading coupons...</p>
          ) : coupons.length === 0 ? (
            <p style={{ margin: 0, padding: '16px', color: '#565959', fontSize: '13px' }}>No active coupons available.</p>
          ) : (
            <div style={{ display: 'grid', gap: '1px', backgroundColor: '#eceff3' }}>
              {coupons.map((coupon) => (
                <article key={coupon.coupon_code} style={{ background: '#fff', padding: '12px 16px', display: 'grid', gap: '4px' }}>
                  <p style={{ margin: 0, fontSize: '13px', fontWeight: 700, color: '#111' }}>{coupon.coupon_code}</p>
                  <p style={{ margin: 0, fontSize: '13px', color: '#334' }}>{coupon.title}</p>
                  <p style={{ margin: 0, fontSize: '12px', color: '#565959' }}>
                    Type: {coupon.discount_type} · Value: {coupon.discount_value}
                    {coupon.max_discount_amount != null ? ` · Max ${coupon.max_discount_amount}` : ''}
                  </p>
                  <p style={{ margin: 0, fontSize: '12px', color: '#565959' }}>
                    Min order: {coupon.min_order_amount} · {coupon.is_stackable ? 'Stackable' : 'Non-stackable'} · Expires: {formatDate(coupon.expires_at)}
                  </p>
                  <div>
                    <button
                      type="button"
                      onClick={() => navigate(`/checkout?coupon=${encodeURIComponent(coupon.coupon_code)}`)}
                      style={{
                        marginTop: '6px',
                        border: '1px solid #d5d9d9',
                        borderRadius: '999px',
                        background: '#ffd814',
                        color: '#111',
                        fontSize: '12px',
                        fontWeight: 700,
                        padding: '7px 12px',
                        cursor: 'pointer',
                      }}
                    >
                      Redeem at checkout
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        <section style={{ border: '1px solid #d5d9d9', borderRadius: '10px', overflow: 'hidden' }}>
          <div style={{ padding: '14px 16px', borderBottom: '1px solid #d5d9d9', backgroundColor: '#f8f9fb' }}>
            <h3 style={{ margin: 0, fontSize: '18px', color: '#111' }}>Recent points history</h3>
          </div>

          {loading ? (
            <p style={{ margin: 0, padding: '16px', color: '#565959', fontSize: '13px' }}>Loading point activity...</p>
          ) : ledger.length === 0 ? (
            <p style={{ margin: 0, padding: '16px', color: '#565959', fontSize: '13px' }}>No point transactions yet.</p>
          ) : (
            <div style={{ display: 'grid', gap: '1px', backgroundColor: '#eceff3' }}>
              {ledger.map((item) => (
                <article key={item.id} style={{ background: '#fff', padding: '12px 16px', display: 'grid', gap: '4px', gridTemplateColumns: '1fr auto' }}>
                  <div>
                    <p style={{ margin: 0, fontSize: '13px', fontWeight: 700, color: '#111' }}>{item.transaction_type}</p>
                    <p style={{ margin: 0, fontSize: '12px', color: '#565959' }}>
                      Source: {item.source_type}{item.source_ref ? ` (${item.source_ref})` : ''}
                    </p>
                    <p style={{ margin: 0, fontSize: '12px', color: '#565959' }}>{formatDate(item.created_at)}</p>
                  </div>
                  <p style={{ margin: 0, fontSize: '14px', fontWeight: 800, color: item.points_delta >= 0 ? '#0f6d3a' : '#b12704' }}>
                    {item.points_delta >= 0 ? '+' : ''}{item.points_delta} pt
                  </p>
                </article>
              ))}
            </div>
          )}
        </section>
      </section>
    </main>
  )
}