import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import './AiCollectionPage.css'
import {
  getAiCollectionById,
  getCurrentUserId,
  getAiCollection,
  getSessionId,
  getProductDetail,
  logAiCollectionEvent,
} from '../services/api'
import {
  ProductCard,
  ProductDetailDrawer,
} from '../utils/productHelpers'

const regenerateSuffixes = [
  'with warm textures and cozy layers',
  'for premium hotel-like comfort',
  'with bold contrasts and statement decor',
  'for compact modern apartments',
  'with calm natural tones and soft lighting',
]

function buildDefaultPrompt(heroTitle) {
  const title = (heroTitle || '').trim()
  if (!title) return 'curate an AI collection for modern furniture and home decor'
  return `curate an AI furniture and decor collection inspired by: ${title}`
}

function nextRegeneratedPrompt(basePrompt) {
  const suffix = regenerateSuffixes[Math.floor(Math.random() * regenerateSuffixes.length)]
  return `${basePrompt.replace(/\s+/g, ' ').trim()} ${suffix}`
}

export default function AiCollectionPage({ onAddToCart }) {
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()

  const heroTitle = searchParams.get('heroTitle') || ''
  const heroImageUrl = searchParams.get('heroImageUrl') || ''
  const seed = searchParams.get('seed') || 'default'
  const collectionId = searchParams.get('cid') || ''

  const [prompt, setPrompt] = useState(searchParams.get('prompt') || '')
  const [collection, setCollection] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [sharing, setSharing] = useState(false)

  const effectivePrompt = useMemo(() => {
    const fromUrl = (searchParams.get('prompt') || '').trim()
    if (fromUrl) return fromUrl
    return buildDefaultPrompt(heroTitle)
  }, [heroTitle, searchParams])

  useEffect(() => {
    setPrompt(effectivePrompt)
  }, [effectivePrompt])

  useEffect(() => {
    const hasPrompt = Boolean((searchParams.get('prompt') || '').trim())
    if (hasPrompt) return

    const next = new URLSearchParams(searchParams)
    next.set('prompt', buildDefaultPrompt(heroTitle))
    next.set('seed', seed || 'default')
    setSearchParams(next, { replace: true })
  }, [heroTitle, searchParams, seed, setSearchParams])

  useEffect(() => {
    const currentPrompt = (searchParams.get('prompt') || '').trim()
    setLoading(true)
    setError('')

    const loader = collectionId
      ? getAiCollectionById(collectionId)
      : getAiCollection({
        prompt: currentPrompt,
        heroTitle,
        heroImageUrl,
        seed,
        limit: 24,
      })

    loader
      .then((res) => {
        const data = res.data || null
        setCollection(data)

        if (!collectionId && data?.collection_id) {
          const next = new URLSearchParams(searchParams)
          next.set('cid', data.collection_id)
          setSearchParams(next, { replace: true })
        }
      })
      .catch(() => setError('Unable to generate AI collection right now. Please try again.'))
      .finally(() => setLoading(false))
  }, [collectionId, heroImageUrl, heroTitle, searchParams, seed, setSearchParams])

  const handleSelectProduct = async (productId) => {
    const identity = {
      userId: getCurrentUserId(),
      sessionId: getSessionId(),
    }
    const item = (collection?.items || []).find((entry) => entry.id === productId)
    if (collection?.collection_id) {
      logAiCollectionEvent({
        collectionId: collection.collection_id,
        productId,
        eventType: 'click',
        collectionItemId: item?.collection_item_id,
        userId: Number.isInteger(identity.userId) ? identity.userId : null,
        sessionId: identity.sessionId,
        contextQuery: collection?.journey?.prompt,
      }).catch(() => {})
    }

    setDetailLoading(true)
    try {
      const res = await getProductDetail(productId)
      setSelectedProduct(res.data || null)
    } catch {
      setSelectedProduct(null)
    } finally {
      setDetailLoading(false)
    }
  }

  const handleRegenerate = () => {
    const basePrompt = (prompt || '').trim() || buildDefaultPrompt(heroTitle)
    const regenerated = nextRegeneratedPrompt(basePrompt)
    const next = new URLSearchParams(searchParams)
    next.set('prompt', regenerated)
    next.set('seed', `${Date.now()}`)
    next.delete('cid')
    setSearchParams(next)
  }

  const handlePromptSubmit = (event) => {
    event.preventDefault()
    const trimmed = prompt.trim()
    if (!trimmed) return

    const next = new URLSearchParams(searchParams)
    next.set('prompt', trimmed)
    next.set('seed', `${Date.now()}`)
    next.delete('cid')
    setSearchParams(next)
  }

  const handleAddToCartWithFeedback = (product) => {
    onAddToCart?.(product)

    const identity = {
      userId: getCurrentUserId(),
      sessionId: getSessionId(),
    }
    const item = (collection?.items || []).find((entry) => entry.id === product.id)
    if (!collection?.collection_id) return

    logAiCollectionEvent({
      collectionId: collection.collection_id,
      productId: product.id,
      eventType: 'add_to_cart',
      collectionItemId: item?.collection_item_id,
      userId: Number.isInteger(identity.userId) ? identity.userId : null,
      sessionId: identity.sessionId,
      contextQuery: collection?.journey?.prompt,
    }).catch(() => {})
  }

  const handleShare = async () => {
    try {
      setSharing(true)
      await navigator.clipboard.writeText(window.location.href)
    } catch {
      // Ignore clipboard failures silently.
    } finally {
      setTimeout(() => setSharing(false), 1400)
    }
  }

  return (
    <>
      <main className="ai010-main">
        <section className="ai010-hero">
          {heroImageUrl && (
            <img className="ai010-hero-image" src={heroImageUrl} alt={heroTitle || 'AI collection'} loading="lazy" />
          )}
          <div className="ai010-hero-overlay" />
          <div className="ai010-hero-content">
            <span className="ai010-kicker">AI Collection Studio</span>
            <h1>{collection?.copy?.title || heroTitle || 'AI Curated Collection'}</h1>
            <p>{collection?.copy?.subtitle || 'Dynamic recommendations generated from your intent and style.'}</p>
            {collection?.copy?.story_intro && (
              <p>{collection.copy.story_intro}</p>
            )}
            <div className="ai010-badge-row">
              {(collection?.copy?.badges || ['AI Curated', 'Intent Aware']).map((badge) => (
                <span key={badge} className="ai010-badge">{badge}</span>
              ))}
            </div>
          </div>
        </section>

        <section className="ai010-controls">
          <form className="ai010-prompt-form" onSubmit={handlePromptSubmit}>
            <label htmlFor="ai-prompt">Prompt</label>
            <textarea
              id="ai-prompt"
              value={prompt}
              onChange={(event) => setPrompt(event.target.value)}
              placeholder="Describe the mood, budget, and aesthetic for this collection"
              rows={3}
            />
            <div className="ai010-actions">
              <button type="submit" className="ai010-btn ai010-btn--primary">Update Collection</button>
              <button type="button" className="ai010-btn" onClick={handleRegenerate}>Regenerate Collection</button>
              <button type="button" className="ai010-btn" onClick={handleShare}>{sharing ? 'Link Copied' : 'Copy Share Link'}</button>
              <button type="button" className="ai010-btn" onClick={() => navigate('/')}>Back to Home</button>
            </div>
          </form>

          {collection?.journey && (
            <aside className="ai010-journey">
              <h3>AI Journey</h3>
              <p><strong>Intent:</strong> {collection.journey.intent.replaceAll('_', ' ')}</p>
              <p><strong>Price Tone:</strong> {collection.journey.price_hint}</p>
              <p><strong>Source:</strong> {collection.journey.source}</p>
              <p><strong>Seed:</strong> {collection.journey.seed}</p>
            </aside>
          )}
        </section>

        <section className="ai010-results">
          {loading && <p className="hm010-loading">Generating AI collection...</p>}
          {!loading && error && <p className="hm010-loading">{error}</p>}
          {!loading && !error && !collection?.items?.length && (
            <p className="hm010-loading">No products matched this collection prompt yet.</p>
          )}

          {!loading && !error && Boolean(collection?.items?.length) && (
            <>
              <div className="ai010-results-head">
                <h2>AI Product Collection</h2>
                <span>{collection.items.length} items</span>
              </div>
              <div className="ai010-grid">
                {collection.items.map((item) => (
                  <ProductCard
                    key={item.id}
                    product={{
                      ...item,
                      reason: 'ai_collection',
                      reason_text: item.ai_copy_snippet || item.ai_reason_short,
                    }}
                    onSelect={handleSelectProduct}
                    onAddToCart={handleAddToCartWithFeedback}
                    trackingContext={`ai-collection:${collection.journey.intent}`}
                  />
                ))}
              </div>
            </>
          )}
        </section>
      </main>

      <ProductDetailDrawer
        product={selectedProduct}
        loading={detailLoading}
        onClose={() => setSelectedProduct(null)}
        onSelectSimilar={handleSelectProduct}
        onAddToCart={handleAddToCartWithFeedback}
      />
    </>
  )
}
