import { useEffect, useRef, useState } from 'react'
import { claimScratchReward } from '../services/api'
import './AemCartScratchBanner.css'

const SCRATCH_API_URL = import.meta.env.VITE_AEM_SCRATCH_URL || '/aem-api/bin/wknd/cart-scratch'
const REVEAL_THRESHOLD = 0.15
const SCRATCH_RADIUS = 22
const POINT_STEP = 50
export const SCRATCH_POINTS_STORAGE_KEY = 'wknd-cart-scratch-points'

const FALLBACK_CONFIG = {
  enabled: true,
  id: 'cart-scratch-default',
  title: 'Scratch to win bonus points',
  subtitle: 'Scratch anytime to reveal your reward.',
  winProbability: 0.55,
  minPoints: 50,
  maxPoints: 500,
  loseMessage: 'Try next time.',
}

const asFiniteNumber = (value, fallback) => {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : fallback
}

const clamp = (value, min, max) => Math.min(max, Math.max(min, value))

const resolveConfig = (payload) => {
  const data = payload && typeof payload === 'object' ? payload : {}
  const winProbability = clamp(asFiniteNumber(data.winProbability, FALLBACK_CONFIG.winProbability), 0, 1)
  const minPoints = Math.max(0, Math.floor(asFiniteNumber(data.minPoints, FALLBACK_CONFIG.minPoints)))
  const maxPoints = Math.max(minPoints, Math.floor(asFiniteNumber(data.maxPoints, FALLBACK_CONFIG.maxPoints)))

  return {
    enabled: data.enabled !== false,
    id: String(data.id || FALLBACK_CONFIG.id),
    title: String(data.title || FALLBACK_CONFIG.title),
    subtitle: String(data.subtitle || FALLBACK_CONFIG.subtitle),
    winProbability,
    minPoints,
    maxPoints,
    loseMessage: String(data.loseMessage || FALLBACK_CONFIG.loseMessage),
  }
}

export default function AemCartScratchBanner({ onPointsResolved = () => {} }) {
  const [config, setConfig] = useState(FALLBACK_CONFIG)
  const [minimized, setMinimized] = useState(false)
  const [revealed, setRevealed] = useState(false)
  const [scratchStarted, setScratchStarted] = useState(false)
  const [isDrawing, setIsDrawing] = useState(false)
  const [isResolving, setIsResolving] = useState(false)
  const [result, setResult] = useState(null)
  const canvasRef = useRef(null)
  const drawAreaRef = useRef(null)

  useEffect(() => {
    let cancelled = false

    fetch(SCRATCH_API_URL, {
      method: 'GET',
      headers: { Accept: 'application/json' },
    })
      .then(async (response) => {
        if (!response.ok) throw new Error(`Scratch request failed (${response.status})`)
        const contentType = response.headers.get('content-type') || ''
        if (!contentType.includes('application/json')) throw new Error('Scratch endpoint returned non-JSON response')
        return response.json()
      })
      .then((data) => {
        if (cancelled) return
        setConfig(resolveConfig(data))
      })
      .catch(() => {
        if (cancelled) return
        setConfig(FALLBACK_CONFIG)
      })

    return () => {
      cancelled = true
    }
  }, [])

  const unlocked = true

  useEffect(() => {
    const canvas = canvasRef.current
    const area = drawAreaRef.current
    if (!canvas || !area || revealed) return undefined

    const context = canvas.getContext('2d')
    if (!context) return undefined

    const width = area.clientWidth
    const height = area.clientHeight
    canvas.width = width
    canvas.height = height

    context.globalCompositeOperation = 'source-over'
    context.fillStyle = '#d6dce5'
    context.fillRect(0, 0, width, height)

    const gradient = context.createLinearGradient(0, 0, width, height)
    gradient.addColorStop(0, '#f4f7fb')
    gradient.addColorStop(1, '#c7d1dd')
    context.fillStyle = gradient
    context.fillRect(0, 0, width, height)

    context.fillStyle = 'rgba(0, 0, 0, 0.18)'
    context.font = "700 16px 'Segoe UI', sans-serif"
    context.textAlign = 'center'
    context.fillText('Scratch here', width / 2, height / 2 + 5)

    return undefined
  }, [revealed, unlocked])

  const buildFallbackResult = () => {
    const won = Math.random() <= config.winProbability
    let points = 0

    if (won) {
      const minSteps = Math.max(1, Math.ceil(config.minPoints / POINT_STEP))
      const maxSteps = Math.max(minSteps, Math.floor(config.maxPoints / POINT_STEP))
      const rolledSteps = minSteps + Math.floor(Math.random() * (maxSteps - minSteps + 1))
      points = rolledSteps * POINT_STEP
    }

    return { won, points }
  }

  const getRelativePosition = (event) => {
    const canvas = canvasRef.current
    if (!canvas) return null

    const rect = canvas.getBoundingClientRect()
    return {
      x: event.clientX - rect.left,
      y: event.clientY - rect.top,
    }
  }

  const getScratchRatio = () => {
    const canvas = canvasRef.current
    if (!canvas) return 0

    const context = canvas.getContext('2d')
    if (!context) return 0

    const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data
    let transparentPixels = 0

    for (let index = 3; index < pixels.length; index += 4) {
      if (pixels[index] < 15) transparentPixels += 1
    }

    return transparentPixels / (canvas.width * canvas.height)
  }

  const scratch = (event) => {
    if (revealed) return

    const canvas = canvasRef.current
    if (!canvas) return

    const context = canvas.getContext('2d')
    if (!context) return

    const point = getRelativePosition(event)
    if (!point) return

    context.globalCompositeOperation = 'destination-out'
    context.beginPath()
    context.arc(point.x, point.y, SCRATCH_RADIUS, 0, 2 * Math.PI)
    context.fill()

    const scratchRatio = getScratchRatio()
    if (scratchRatio >= REVEAL_THRESHOLD) {
      setRevealed(true)
      setIsDrawing(false)
    }
  }

  const onPointerDown = (event) => {
    if (revealed) return

    event.preventDefault()
    setScratchStarted(true)
    setIsDrawing(true)
    scratch(event)
  }

  const onPointerMove = (event) => {
    if (!isDrawing) return
    event.preventDefault()
    scratch(event)
  }

  const onPointerUp = () => {
    if (!isDrawing) return
    setIsDrawing(false)
  }

  useEffect(() => {
    if (!revealed || result || isResolving) return

    setIsResolving(true)
    claimScratchReward({
      campaignId: config.id,
      sessionId: sessionStorage.getItem('search_session_id') || undefined,
      idempotencyKey: `${config.id}:scratch:${new Date().toISOString().slice(0, 10)}`,
    })
      .then((res) => {
        const data = res?.data || {}
        if (data.outcome_type === 'POINTS' && Number.isFinite(data.points) && data.points > 0) {
          setResult({ won: true, points: data.points })
          return
        }
        setResult({ won: false, points: 0 })
      })
      .catch(() => {
        setResult(buildFallbackResult())
      })
      .finally(() => {
        setIsResolving(false)
      })
  }, [config.id, isResolving, result, revealed])

  const revealedResult = result

  useEffect(() => {
    if (!revealed || !revealedResult) return

    const awardedPoints = revealedResult.won ? revealedResult.points : 0
    localStorage.setItem(SCRATCH_POINTS_STORAGE_KEY, String(awardedPoints))
    onPointsResolved(awardedPoints)
  }, [onPointsResolved, revealed, revealedResult])

  useEffect(() => {
    if (!revealed) return undefined

    const timer = window.setTimeout(() => {
      setMinimized(true)
    }, 1400)

    return () => {
      window.clearTimeout(timer)
    }
  }, [revealed])

  if (!config.enabled) {
    return null
  }

  if (minimized) {
    return (
      <button
        type="button"
        className="cart-scratch-minimized-tab"
        onClick={() => setMinimized(false)}
        aria-label="Open scratch popup"
      >
        Scratch & Win
      </button>
    )
  }

  return (
    <section className="cart-scratch-banner" aria-label="Scratch to win points">
      <button
        type="button"
        className="cart-scratch-close"
        onClick={() => setMinimized(true)}
        aria-label="Minimize scratch popup"
      >
        −
      </button>
      <p className="cart-scratch-badge">AEM Campaign</p>
      <h3>{config.title}</h3>
      <p className="cart-scratch-subtitle">{config.subtitle}</p>

      <div
        className={`cart-scratch-card${unlocked ? ' is-unlocked' : ''}${revealed ? ' is-revealed' : ''}`}
        ref={drawAreaRef}
      >
        <div className="cart-scratch-result" aria-live="polite">
          {revealed && isResolving && <strong>Checking reward...</strong>}
          {revealed && revealedResult?.won && (
            <>
              <strong>+{revealedResult.points} points</strong>
            </>
          )}
          {revealed && revealedResult && !revealedResult.won && (
            <>
              <strong>{config.loseMessage}</strong>
            </>
          )}
        </div>

        {!revealed && (
          <canvas
            ref={canvasRef}
            className="cart-scratch-canvas"
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
            onPointerLeave={onPointerUp}
            aria-label="Scratch card area"
            role="img"
          />
        )}
      </div>

      {!scratchStarted && <p className="cart-scratch-help">Drag your cursor or finger on the card to reveal the outcome.</p>}
      {revealed && <p className="cart-scratch-footnote">Result locked for this session.</p>}
    </section>
  )
}
