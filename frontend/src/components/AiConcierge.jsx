import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { sendChatMessage } from '../services/api'
import './AiConcierge.css'

// ─── Persistence keys ─────────────────────────────────────────────────────────
const STORAGE_KEY = 'aic_conversation_v2'
const MAX_HISTORY_TURNS = 20

// ─── Default greeting shown on first open ─────────────────────────────────────
const GREETING_MESSAGE = {
  role: 'assistant',
  content:
    "Hi! I'm your HomeDeco AI concierge. Tell me what you're shopping for and I'll help you find the right pieces.",
  chips: [
    { id: 'move_out', label: 'Moving out', kind: 'scenario' },
    { id: 'wfh_setup', label: 'Home office setup', kind: 'scenario' },
    { id: 'guest_preparation', label: 'Hosting guests', kind: 'scenario' },
    { id: 'festival_prep', label: 'Festival decor', kind: 'scenario' },
    { id: 'new_baby', label: 'New baby essentials', kind: 'scenario' },
    { id: 'browse', label: 'Just browsing', kind: 'action' },
  ],
}

// ─── Natural-language turn sent when a scenario chip is tapped ────────────────
const SCENARIO_INTRO = {
  move_out: 'I am moving out and need supplies.',
  wfh_setup: 'I want to set up a home office.',
  guest_preparation: 'I am hosting guests soon.',
  festival_prep: 'I am preparing for a festival.',
  new_baby: 'I am shopping for a new baby.',
  browse: 'I just want to browse popular items.',
}

// ─── Small product card shown inline in the chat ─────────────────────────────
function ChatProductCard({ product, onAddToCart, onOpen }) {
  const price = Number(product.price || 0).toLocaleString('ja-JP')
  return (
    <div className="aic-product-card" role="group" aria-label={product.title}>
      <button
        type="button"
        className="aic-product-clickzone"
        onClick={() => onOpen(product)}
        aria-label={`View ${product.title}`}
      >
        {product.primary_image_url ? (
          <img src={product.primary_image_url} alt={product.title} className="aic-product-img" loading="lazy" />
        ) : (
          <div className="aic-product-img aic-product-img--placeholder" aria-hidden="true" />
        )}
        <div className="aic-product-info">
          <p className="aic-product-title">{product.title}</p>
          {product.brand && <p className="aic-product-brand">{product.brand}</p>}
          <p className="aic-product-price">¥{price}</p>
          {product.ai_reason && (
            <p className="aic-product-reason" title={product.ai_reason}>
              <span className="aic-product-reason-badge">AI</span>
              {product.ai_reason}
            </p>
          )}
        </div>
      </button>
      {onAddToCart && (
        <button
          type="button"
          className="aic-product-add"
          onClick={() => onAddToCart(product)}
          aria-label={`Add ${product.title} to cart`}
        >
          + Cart
        </button>
      )}
    </div>
  )
}

// ─── Message bubble ───────────────────────────────────────────────────────────
function MessageBubble({ msg, onChipSelect, onAddToCart, onOpenProduct }) {
  const isUser = msg.role === 'user'
  return (
    <div className={`aic-msg aic-msg--${isUser ? 'user' : 'bot'}`}>
      {!isUser && (
        <div className="aic-bot-avatar" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" strokeLinecap="round" />
            <circle cx="12" cy="12" r="4" />
          </svg>
        </div>
      )}
      <div className="aic-msg-body">
        {msg.content && <p className="aic-msg-text">{msg.content}</p>}

        {msg.chips && msg.chips.length > 0 && !msg.done && (
          <div className="aic-chips">
            {msg.chips.map((chip) => (
              <button
                key={chip.id}
                type="button"
                className={`aic-chip aic-chip--${chip.kind || 'clarify'}`}
                onClick={() => onChipSelect(chip, msg.id)}
              >
                {chip.label}
              </button>
            ))}
          </div>
        )}

        {msg.products && msg.products.length > 0 && (
          <div className="aic-products-grid">
            {msg.products.map((p) => (
              <ChatProductCard
                key={p.id}
                product={p}
                onAddToCart={onAddToCart}
                onOpen={onOpenProduct}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

// ─── Main component ───────────────────────────────────────────────────────────
export default function AiConcierge({ onAddToCart }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState([])
  const [inputText, setInputText] = useState('')
  const [loading, setLoading] = useState(false)
  const [sessionId, setSessionId] = useState(null)
  const [chatContext, setChatContext] = useState({})   // persistent filters across turns
  const [voiceListening, setVoiceListening] = useState(false)

  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)
  const recognitionRef = useRef(null)

  // ── Hydrate from sessionStorage so reopening the widget restores state ────
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY)
      if (!raw) return
      const parsed = JSON.parse(raw)
      if (parsed?.messages?.length) setMessages(parsed.messages)
      if (parsed?.sessionId) setSessionId(parsed.sessionId)
      if (parsed?.context) setChatContext(parsed.context)
    } catch { /* ignore corrupt storage */ }
  }, [])

  // ── Persist on change ─────────────────────────────────────────────────────
  useEffect(() => {
    if (!messages.length) return
    try {
      sessionStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ messages, sessionId, context: chatContext }),
      )
    } catch { /* quota / disabled */ }
  }, [messages, sessionId, chatContext])

  // ── Autoscroll ────────────────────────────────────────────────────────────
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, loading])

  // ── Focus input when opening ──────────────────────────────────────────────
  useEffect(() => {
    if (open) setTimeout(() => inputRef.current?.focus(), 120)
  }, [open])

  // ── History payload sent to backend (role + content only) ────────────────
  const historyPayload = useMemo(() => {
    return messages
      .filter((m) => m.role === 'user' || m.role === 'assistant')
      .slice(-MAX_HISTORY_TURNS)
      .map((m) => ({ role: m.role, content: m.content || '' }))
      .filter((m) => m.content.trim().length > 0)
  }, [messages])

  // ── Show greeting on first open ───────────────────────────────────────────
  const openConcierge = useCallback(() => {
    setOpen(true)
    if (messages.length === 0) {
      setMessages([{ ...GREETING_MESSAGE, id: 'greeting' }])
    }
  }, [messages.length])

  const closeConcierge = useCallback(() => setOpen(false), [])

  // ── External open trigger — the Home hero "HomeDeco AI" pill (and any
  // other place that dispatches the event) opens the concierge globally.
  useEffect(() => {
    const handler = () => openConcierge()
    window.addEventListener('open-ai-concierge', handler)
    return () => window.removeEventListener('open-ai-concierge', handler)
  }, [openConcierge])

  // ── Reset conversation ────────────────────────────────────────────────────
  const resetConversation = useCallback(() => {
    setMessages([{ ...GREETING_MESSAGE, id: `greeting-${Date.now()}` }])
    setSessionId(null)
    setChatContext({})
    setInputText('')
    try { sessionStorage.removeItem(STORAGE_KEY) } catch { /* ignore */ }
  }, [])

  // ── Mark chips on a message as consumed ───────────────────────────────────
  const markMessageDone = useCallback((msgId) => {
    setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, done: true } : m)))
  }, [])

  // ── Send message to backend & append response ─────────────────────────────
  const sendMessage = useCallback(async (text, { hiddenUserBubble = false } = {}) => {
    const trimmed = (text || '').trim()
    if (!trimmed || loading) return

    setInputText('')

    // Append the user's turn (unless the caller wants to skip showing it).
    const userMsg = { id: `user-${Date.now()}`, role: 'user', content: trimmed }
    if (!hiddenUserBubble) {
      setMessages((prev) => [...prev, userMsg])
    }

    setLoading(true)
    try {
      const res = await sendChatMessage({
        message: trimmed,
        history: hiddenUserBubble
          ? historyPayload
          : [...historyPayload, { role: 'user', content: trimmed }],
        sessionId,
        context: chatContext,
      })
      const data = res?.data || {}

      if (data.session_id) setSessionId(data.session_id)

      // Merge server-detected filters into persistent context so future turns
      // remember budget / style even if the user chats about something else.
      if (data.detected_filters && Object.keys(data.detected_filters).length > 0) {
        setChatContext((prev) => ({
          ...prev,
          filters: { ...(prev.filters || {}), ...data.detected_filters },
        }))
      }

      const assistantMsg = {
        id: `bot-${Date.now()}`,
        role: 'assistant',
        content: data.reply || '',
        chips: data.chips || [],
        products: data.show_products ? (data.products || []) : [],
        source: data.source,
        searchQuery: data.search_query || null,
        intent: data.intent || null,
        done: false,
      }
      setMessages((prev) => [...prev, assistantMsg])
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: "Sorry — I couldn't reach the AI service right now. Please try again in a moment.",
          chips: [{ id: 'retry', label: 'Try again', kind: 'action' }],
          done: false,
        },
      ])
    } finally {
      setLoading(false)
    }
  }, [chatContext, historyPayload, loading, sessionId])

  // ── Handle chip clicks ────────────────────────────────────────────────────
  const handleChipSelect = useCallback((chip, msgId) => {
    // Action chips have known IDs and route to specific behaviors.
    if (chip.kind === 'action') {
      markMessageDone(msgId)
      const cid = chip.id
      if (cid === 'start_over' || cid === 'reset') {
        resetConversation()
        return
      }
      if (cid === 'see_all' || cid === 'see_all_results') {
        const msg = messages.find((m) => m.id === msgId)
        const q = msg?.searchQuery || inputText || 'home decor'
        navigate(`/search?q=${encodeURIComponent(q)}`)
        setOpen(false)
        return
      }
      if (cid === 'retry') {
        const lastUser = [...messages].reverse().find((m) => m.role === 'user')
        if (lastUser) sendMessage(lastUser.content, { hiddenUserBubble: true })
        return
      }
      if (cid === 'cheaper' || cid === 'cheaper_options') {
        sendMessage('Show me cheaper options.')
        return
      }
      if (cid === 'different_style') {
        sendMessage('Show me a different style.')
        return
      }
      if (cid === 'browse') {
        sendMessage('Show me popular home decor and furniture.')
        return
      }
      // Fallback — send the label as a message.
      sendMessage(chip.label)
      return
    }

    // Scenario / clarify / budget / style / category chips: the label is
    // exactly what a shopper would type. We consume chips on the current
    // message and send the label as the next user turn.
    markMessageDone(msgId)
    const scenarioIntro = SCENARIO_INTRO[chip.id]
    sendMessage(scenarioIntro || chip.label)
  }, [inputText, markMessageDone, messages, navigate, resetConversation, sendMessage])

  // ── Send free-text on Enter ───────────────────────────────────────────────
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage(inputText)
    }
  }

  // ── Voice input via Web Speech API (graceful no-op where unsupported) ─────
  const toggleVoice = useCallback(() => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SR) return

    if (voiceListening && recognitionRef.current) {
      recognitionRef.current.stop()
      setVoiceListening(false)
      return
    }

    const recognition = new SR()
    recognition.lang = navigator.language || 'en-US'
    recognition.interimResults = false
    recognition.maxAlternatives = 1
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || ''
      if (transcript) sendMessage(transcript)
    }
    recognition.onerror = () => setVoiceListening(false)
    recognition.onend = () => setVoiceListening(false)
    recognitionRef.current = recognition
    setVoiceListening(true)
    try { recognition.start() } catch { setVoiceListening(false) }
  }, [sendMessage, voiceListening])

  // ── Open product (routes to search results with title as query) ──────────
  const handleOpenProduct = useCallback((product) => {
    navigate(`/search?q=${encodeURIComponent(product.title)}`)
    setOpen(false)
  }, [navigate])

  const voiceSupported = typeof window !== 'undefined'
    && !!(window.SpeechRecognition || window.webkitSpeechRecognition)

  // On the home route the hero-overlaid "HomeDeco AI" pill acts as the
  // primary trigger, so we hide the floating FAB to avoid duplication and
  // to keep it clear of the cart pop-up. FAB stays available on every other
  // route.
  const isHomeRoute = location.pathname === '/' || location.pathname === ''

  return (
    <>
      {/* Floating trigger — hidden on home so it doesn't collide with cart popup */}
      {!open && !isHomeRoute && (
        <button
          type="button"
          className="aic-fab"
          onClick={openConcierge}
          aria-label="Open HomeDeco AI shopping assistant"
        >
          <span className="aic-fab-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
              <circle cx="8" cy="10" r="1" fill="currentColor" />
              <circle cx="12" cy="10" r="1" fill="currentColor" />
              <circle cx="16" cy="10" r="1" fill="currentColor" />
            </svg>
          </span>
          <span className="aic-fab-label">HomeDeco AI</span>
          <span className="aic-fab-pulse" aria-hidden="true" />
        </button>
      )}

      {/* Chat panel */}
      {open && (
        <div className="aic-panel" role="dialog" aria-modal="true" aria-label="HomeDeco AI shopping assistant">
          <div className="aic-header">
            <div className="aic-header-brand">
              <span className="aic-header-star" aria-hidden="true">✦</span>
              <div>
                <div className="aic-header-title">HomeDeco AI</div>
                <div className="aic-header-subtitle">Shopping concierge · online</div>
              </div>
            </div>
            <div className="aic-header-actions">
              <button
                type="button"
                className="aic-icon-btn"
                onClick={resetConversation}
                aria-label="Start new conversation"
                title="New conversation"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" strokeLinecap="round" />
                  <path d="M3 3v5h5" strokeLinecap="round" />
                </svg>
              </button>
              <button
                type="button"
                className="aic-icon-btn"
                onClick={closeConcierge}
                aria-label="Close"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M18 6 6 18M6 6l12 12" strokeLinecap="round" />
                </svg>
              </button>
            </div>
          </div>

          <div className="aic-messages" role="log" aria-live="polite">
            {messages.map((msg) => (
              <MessageBubble
                key={msg.id}
                msg={msg}
                onChipSelect={handleChipSelect}
                onAddToCart={onAddToCart}
                onOpenProduct={handleOpenProduct}
              />
            ))}

            {loading && (
              <div className="aic-msg aic-msg--bot">
                <div className="aic-bot-avatar" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <circle cx="12" cy="12" r="4" />
                  </svg>
                </div>
                <div className="aic-msg-body">
                  <div className="aic-typing" aria-label="Assistant is thinking">
                    <span /><span /><span />
                  </div>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <div className="aic-input-area">
            <input
              ref={inputRef}
              className="aic-input"
              type="text"
              placeholder="Ask me any shopping question…"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={loading}
              aria-label="Type your shopping question"
            />
            {voiceSupported && (
              <button
                type="button"
                className={`aic-icon-btn aic-mic-btn ${voiceListening ? 'aic-mic-btn--active' : ''}`}
                onClick={toggleVoice}
                aria-label={voiceListening ? 'Stop voice input' : 'Start voice input'}
                title="Voice input"
              >
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="9" y="3" width="6" height="12" rx="3" />
                  <path d="M5 11a7 7 0 0 0 14 0M12 18v3" strokeLinecap="round" />
                </svg>
              </button>
            )}
            <button
              type="button"
              className="aic-send-btn"
              onClick={() => sendMessage(inputText)}
              disabled={loading || !inputText.trim()}
              aria-label="Send"
            >
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M22 2 11 13M22 2 15 22 11 13 2 9l20-7z" strokeLinejoin="round" />
              </svg>
            </button>
          </div>
        </div>
      )}
    </>
  )
}
