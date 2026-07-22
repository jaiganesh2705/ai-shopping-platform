import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getAiUsageSummary } from '../services/api'

const RANGE_OPTIONS = [
  { label: '7 days', value: 7 },
  { label: '14 days', value: 14 },
  { label: '30 days', value: 30 },
]

function formatCost(value) {
  const num = Number(value || 0)
  return `$${num.toFixed(4)}`
}

function DailyCostChart({ data }) {
  const maxCost = useMemo(
    () => data.reduce((max, entry) => Math.max(max, Number(entry.estimated_cost_usd || 0)), 0),
    [data]
  )

  if (!data.length) {
    return (
      <div style={{ padding: '20px', color: '#666' }}>
        No AI usage recorded yet in this range.
      </div>
    )
  }

  return (
    <div
      style={{
        display: 'grid',
        gridTemplateColumns: `repeat(${data.length}, minmax(0, 1fr))`,
        gap: '6px',
        alignItems: 'end',
        height: '220px',
        padding: '12px 4px',
        borderBottom: '1px solid #d5d9d9',
      }}
      aria-label="Daily AI cost bar chart"
    >
      {data.map((entry) => {
        const cost = Number(entry.estimated_cost_usd || 0)
        const barHeight = maxCost > 0 ? Math.max(6, (cost / maxCost) * 200) : 6
        return (
          <div
            key={entry.date}
            style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', height: '100%' }}
          >
            <div
              title={`${entry.date}: ${formatCost(cost)} • ${entry.calls} calls`}
              style={{
                width: '100%',
                height: `${barHeight}px`,
                background: 'linear-gradient(180deg, #7c3aed, #0058a3)',
                borderRadius: '6px 6px 2px 2px',
                marginTop: 'auto',
              }}
            />
            <span style={{ fontSize: '10px', color: '#565959', marginTop: '6px' }}>{entry.date.slice(5)}</span>
          </div>
        )
      })}
    </div>
  )
}

export default function AiCostPage() {
  const navigate = useNavigate()
  const [days, setDays] = useState(14)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [summary, setSummary] = useState(null)

  useEffect(() => {
    let mounted = true
    setLoading(true)
    setError('')

    getAiUsageSummary(days)
      .then((res) => {
        if (!mounted) return
        setSummary(res.data || null)
      })
      .catch(() => {
        if (!mounted) return
        setSummary(null)
        setError('Unable to load AI cost usage right now.')
      })
      .finally(() => {
        if (mounted) setLoading(false)
      })

    return () => {
      mounted = false
    }
  }, [days])

  const totals = summary?.totals || { total_calls: 0, input_tokens: 0, output_tokens: 0, estimated_cost_usd: 0 }
  const daily = summary?.daily || []
  const byFeature = summary?.by_feature || []
  const pricing = summary?.pricing || {}

  return (
    <main style={{ backgroundColor: '#fff', minHeight: 'calc(100vh - 150px)', padding: '28px 20px 56px' }}>
      <section style={{ maxWidth: '1000px', margin: '0 auto' }}>
        <button
          type="button"
          onClick={() => navigate('/mypage')}
          style={{
            border: '1px solid #d5d9d9',
            background: '#fff',
            padding: '8px 14px',
            borderRadius: '999px',
            cursor: 'pointer',
            fontSize: '13px',
            marginBottom: '14px',
          }}
        >
          &larr; Back to Your Account
        </button>

        <h1 style={{ margin: '0 0 14px', color: '#111', fontSize: '26px' }}>AI Cost & Usage</h1>
        <p style={{ margin: '0 0 20px', color: '#565959', fontSize: '13px', lineHeight: 1.4 }}>
          Estimated cost of Vertex AI Gemini calls made from this application. Token counts are
          estimated from request/response size; values are indicative and may differ slightly from
          your actual GCP billing report.
        </p>

        <div style={{ display: 'flex', gap: '8px', marginBottom: '18px', flexWrap: 'wrap' }}>
          {RANGE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => setDays(opt.value)}
              style={{
                padding: '8px 14px',
                borderRadius: '999px',
                border: days === opt.value ? '2px solid #0058a3' : '1.5px solid #d5d9d9',
                background: days === opt.value ? 'linear-gradient(120deg,#e8f0fb,#cfe0ff)' : '#fff',
                fontWeight: days === opt.value ? 700 : 500,
                cursor: 'pointer',
                fontSize: '13px',
              }}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {loading && <p style={{ color: '#666' }}>Loading usage data...</p>}
        {error && <p style={{ color: '#b71c1c' }}>{error}</p>}

        {!loading && !error && (
          <>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                gap: '12px',
                marginBottom: '20px',
              }}
            >
              <div style={{ padding: '16px', border: '1px solid #d5d9d9', borderRadius: '10px', background: '#f8fbff' }}>
                <div style={{ fontSize: '12px', color: '#565959' }}>Total calls</div>
                <div style={{ fontSize: '22px', fontWeight: 800, color: '#111' }}>{totals.total_calls}</div>
              </div>
              <div style={{ padding: '16px', border: '1px solid #d5d9d9', borderRadius: '10px', background: '#f8fbff' }}>
                <div style={{ fontSize: '12px', color: '#565959' }}>Input tokens</div>
                <div style={{ fontSize: '22px', fontWeight: 800, color: '#111' }}>{totals.input_tokens.toLocaleString()}</div>
              </div>
              <div style={{ padding: '16px', border: '1px solid #d5d9d9', borderRadius: '10px', background: '#f8fbff' }}>
                <div style={{ fontSize: '12px', color: '#565959' }}>Output tokens</div>
                <div style={{ fontSize: '22px', fontWeight: 800, color: '#111' }}>{totals.output_tokens.toLocaleString()}</div>
              </div>
              <div style={{ padding: '16px', border: '1px solid #0058a3', borderRadius: '10px', background: 'linear-gradient(135deg,#e8f0fb,#cfe0ff)' }}>
                <div style={{ fontSize: '12px', color: '#0058a3', fontWeight: 700 }}>Estimated cost</div>
                <div style={{ fontSize: '22px', fontWeight: 800, color: '#0058a3' }}>{formatCost(totals.estimated_cost_usd)}</div>
              </div>
            </div>

            <div style={{ marginBottom: '24px' }}>
              <h2 style={{ margin: '0 0 8px', fontSize: '16px', color: '#111' }}>Daily estimated cost</h2>
              <DailyCostChart data={daily} />
            </div>

            <div style={{ marginBottom: '28px' }}>
              <h2 style={{ margin: '0 0 8px', fontSize: '16px', color: '#111' }}>Cost by feature</h2>
              <div style={{ border: '1px solid #d5d9d9', borderRadius: '10px', overflow: 'hidden' }}>
                <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr 1fr', background: '#f5f5f5', padding: '8px 12px', fontSize: '12px', color: '#565959', fontWeight: 700 }}>
                  <div>Feature</div>
                  <div>Calls</div>
                  <div>Input tokens</div>
                  <div>Output tokens</div>
                  <div>Estimated cost</div>
                </div>
                {byFeature.length === 0 && (
                  <div style={{ padding: '14px 12px', color: '#565959', fontSize: '13px' }}>No AI feature usage recorded in this range.</div>
                )}
                {byFeature.map((row) => (
                  <div
                    key={row.feature}
                    style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr 1fr', padding: '10px 12px', borderTop: '1px solid #eee', fontSize: '13px' }}
                  >
                    <div style={{ color: '#111', fontWeight: 600 }}>{row.feature}</div>
                    <div>{row.calls}</div>
                    <div>{row.input_tokens.toLocaleString()}</div>
                    <div>{row.output_tokens.toLocaleString()}</div>
                    <div>{formatCost(row.estimated_cost_usd)}</div>
                  </div>
                ))}
              </div>
            </div>

            <div style={{ fontSize: '12px', color: '#565959' }}>
              Pricing basis: input {pricing.input_price_usd_per_1k}$ / 1K tokens, output {pricing.output_price_usd_per_1k}$ / 1K tokens.
              Change via environment variables <code>AI_INPUT_TOKEN_PRICE_USD_PER_1K</code> and <code>AI_OUTPUT_TOKEN_PRICE_USD_PER_1K</code>.
            </div>
          </>
        )}
      </section>
    </main>
  )
}
