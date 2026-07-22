import { useEffect, useRef, useState } from 'react'
import { useSearchParams, useNavigate } from 'react-router-dom'
import './Home.css'
import {
  extractSearchIntent,
  generateMascot,
  getCategories,
  getCurrentUserId,
  getProductDetail,
  getSearchFilters,
  getSearchSuggestions,
  getSessionId,
  logSearchQuery,
  searchProducts,
} from '../services/api'
import {
  inlineProductFallback,
  currencyFormat,
  ProductCard,
  ProductDetailDrawer,
} from '../utils/productHelpers'
import MascotSticker from '../components/MascotSticker'

export default function SearchResults({ onAddToCart }) {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const searchQuery = searchParams.get('q') || ''
  
  const [results, setResults] = useState([])
  const [loading, setLoading] = useState(false)
  const [totalCount, setTotalCount] = useState(0)
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [intentData, setIntentData] = useState(null)
  const [aiAssistedSearch, setAiAssistedSearch] = useState(false)
  const [mascotData, setMascotData] = useState(null)
  const [mascotLoading, setMascotLoading] = useState(false)
  const mascotCacheRef = useRef(new Map())
  const mascotInFlightRef = useRef(new Set())
  const lastMascotQueryRef = useRef('')

  const MASCOT_LS_PREFIX = 'ai_mascot_v1:'
  const MASCOT_LS_MAX_ENTRIES = 60

  const readMascotFromLocalStorage = (key) => {
    try {
      const raw = window.localStorage?.getItem(MASCOT_LS_PREFIX + key)
      if (!raw) return null
      const parsed = JSON.parse(raw)
      if (parsed && parsed.character_name) return parsed
    } catch {
      /* ignore quota / parse errors */
    }
    return null
  }

  const writeMascotToLocalStorage = (key, data) => {
    try {
      const ls = window.localStorage
      if (!ls) return
      // Evict oldest entries if we're over the soft cap.
      const keys = []
      for (let i = 0; i < ls.length; i++) {
        const k = ls.key(i)
        if (k && k.startsWith(MASCOT_LS_PREFIX)) keys.push(k)
      }
      if (keys.length >= MASCOT_LS_MAX_ENTRIES) {
        keys.slice(0, keys.length - MASCOT_LS_MAX_ENTRIES + 1).forEach((k) => ls.removeItem(k))
      }
      ls.setItem(MASCOT_LS_PREFIX + key, JSON.stringify(data))
    } catch {
      /* ignore quota errors */
    }
  }

  const requestMascot = (query) => {
    const key = String(query || '').trim().toLowerCase()
    if (key.length < 3) return

    // 1. In-memory (this session).
    const cached = mascotCacheRef.current.get(key)
    if (cached) {
      setMascotData(cached)
      setMascotLoading(false)
      lastMascotQueryRef.current = key
      return
    }

    // 2. localStorage (previous sessions / page reloads). Instant render.
    const persisted = readMascotFromLocalStorage(key)
    if (persisted) {
      mascotCacheRef.current.set(key, persisted)
      setMascotData(persisted)
      setMascotLoading(false)
      lastMascotQueryRef.current = key
      return
    }

    if (mascotInFlightRef.current.has(key)) return

    // 3. New query — show loading skeleton immediately so the panel is
    //    never blank while Gemini runs. Real e-commerce feel: something
    //    always visible in the corner.
    if (lastMascotQueryRef.current !== key) {
      setMascotData(null)
      lastMascotQueryRef.current = key
    }
    setMascotLoading(true)

    mascotInFlightRef.current.add(key)
    generateMascot(query)
      .then((res) => {
        const data = res?.data
        if (!data?.character_name) return

        // Only persist successful AI-generated mascots. Fallbacks are still
        // shown (so the user always sees a sticker), but we don't cache them
        // so a later visit to the same query gets a fresh AI attempt.
        if (data.source === 'gemini' && !data.fallback_used) {
          mascotCacheRef.current.set(key, data)
          writeMascotToLocalStorage(key, data)
        }
        setMascotData(data)
      })
      .catch(() => {
        // Keep last successful mascot if this request fails.
      })
      .finally(() => {
        mascotInFlightRef.current.delete(key)
        setMascotLoading(false)
      })
  }

  // Filter states
  const [sortBy, setSortBy] = useState('relevance')
  const [brands, setBrands] = useState([])
  const [selectedBrands, setSelectedBrands] = useState([])
  const [minPrice, setMinPrice] = useState(0)
  const [maxPrice, setMaxPrice] = useState(100000)
  const [priceRange, setPriceRange] = useState([0, 100000])
  const [inStock, setInStock] = useState(false)
  const [categories, setCategories] = useState([])
  const [selectedCategory, setSelectedCategory] = useState('')
  const [minRating, setMinRating] = useState(0)
  // AI-based filter facets
  const [colorTones, setColorTones] = useState([])
  const [selectedColorTones, setSelectedColorTones] = useState([])
  const [styles, setStyles] = useState([])
  const [selectedStyles, setSelectedStyles] = useState([])
  const [materials, setMaterials] = useState([])
  const [selectedMaterials, setSelectedMaterials] = useState([])
  const [moods, setMoods] = useState([])
  const [selectedMoods, setSelectedMoods] = useState([])
  const [stockStatus, setStockStatus] = useState({})

  // Load filter options
  useEffect(() => {
    Promise.all([
      getSearchFilters(),
      getCategories(),
    ])
      .then(([filterRes, catRes]) => {
        if (filterRes.data?.brands) setBrands(filterRes.data.brands)
        if (filterRes.data?.price_range) {
          setMinPrice(filterRes.data.price_range.min)
          setMaxPrice(filterRes.data.price_range.max)
          setPriceRange([filterRes.data.price_range.min, filterRes.data.price_range.max])
        }
        // Load AI-based facets — normalize to plain strings (backend may return {label,count} or strings)
        const toStrings = (arr) => (arr || []).map((f) => (typeof f === 'object' ? f.label || String(f) : f)).filter(Boolean)
        if (filterRes.data?.color_tones) setColorTones(toStrings(filterRes.data.color_tones))
        if (filterRes.data?.styles) setStyles(toStrings(filterRes.data.styles))
        if (filterRes.data?.materials) setMaterials(toStrings(filterRes.data.materials))
        if (filterRes.data?.moods) setMoods(toStrings(filterRes.data.moods))
        if (filterRes.data?.stock_status) setStockStatus(filterRes.data.stock_status)
        if (catRes.data?.items) setCategories(catRes.data.items)
      })
      .catch(() => {})
  }, [])

  // Fetch search results with filters
  useEffect(() => {
    if (!searchQuery.trim()) {
      setResults([])
      setTotalCount(0)
      setIntentData(null)
      setAiAssistedSearch(false)
      setMascotData(null)
      setMascotLoading(false)
      lastMascotQueryRef.current = ''
      return
    }

    setLoading(true)

    const trimmedQuery = searchQuery.trim()
    const wordCount = trimmedQuery.split(/\s+/).length
    const styleSignal = /style|vibe|setup|premium|cozy|minimal|modern|look/i.test(trimmedQuery)
    const useSentenceQuery = wordCount >= 3 || styleSignal

    const commonFilters = {
      categoryId: selectedCategory ? parseInt(selectedCategory) : undefined,
      brand: selectedBrands.length > 0 ? selectedBrands[0] : undefined,
      minPrice: priceRange[0],
      maxPrice: priceRange[1],
      inStock,
      sortBy,
      limit: 100,
      offset: 0,
    }

    const applyClientFilters = (items) => {
      if (!Array.isArray(items)) return []
      let filtered = items
      if (minRating > 0) {
        filtered = filtered.filter((p) => Number(p.rating_avg || 0) >= minRating)
      }
      if (selectedBrands.length > 1) {
        const allowedBrands = new Set(selectedBrands.map((b) => (b || '').toLowerCase()))
        filtered = filtered.filter((p) => allowedBrands.has(String(p.brand || '').toLowerCase()))
      }
      // Apply AI-based facet filters
      if (selectedColorTones.length > 0) {
        filtered = filtered.filter((p) => {
          const combined = `${p.title || ''} ${p.short_description || ''} ${p.brand || ''}`.toLowerCase()
          return selectedColorTones.some((tone) => combined.includes(tone.toLowerCase()))
        })
      }
      if (selectedStyles.length > 0) {
        const allowedStyles = new Set(selectedStyles.map((s) => s.toLowerCase()))
        filtered = filtered.filter((p) => {
          const combined = `${p.title || ''} ${p.short_description || ''}`.toLowerCase()
          return selectedStyles.some((style) => combined.includes(style.toLowerCase()))
        })
      }
      if (selectedMaterials.length > 0) {
        const allowedMaterials = new Set(selectedMaterials.map((m) => m.toLowerCase()))
        filtered = filtered.filter((p) => {
          const combined = `${p.title || ''} ${p.short_description || ''}`.toLowerCase()
          return selectedMaterials.some((mat) => combined.includes(mat.toLowerCase()))
        })
      }
      if (selectedMoods.length > 0) {
        const allowedMoods = new Set(selectedMoods.map((m) => m.toLowerCase()))
        filtered = filtered.filter((p) => {
          const combined = `${p.title || ''} ${p.short_description || ''}`.toLowerCase()
          return selectedMoods.some((mood) => combined.includes(mood.toLowerCase()))
        })
      }
      
      // Apply sorting
      switch (sortBy) {
        case 'price_asc':
          filtered = [...filtered].sort((a, b) => Number(a.price || 0) - Number(b.price || 0))
          break
        case 'price_desc':
          filtered = [...filtered].sort((a, b) => Number(b.price || 0) - Number(a.price || 0))
          break
        case 'rating_desc':
          filtered = [...filtered].sort((a, b) => {
            const ratingDiff = Number(b.rating_avg || 0) - Number(a.rating_avg || 0)
            if (ratingDiff !== 0) return ratingDiff
            return Number(b.rating_count || 0) - Number(a.rating_count || 0)
          })
          break
        case 'newest':
          filtered = [...filtered].sort((a, b) => {
            const dateA = new Date(a.updated_at || 0).getTime()
            const dateB = new Date(b.updated_at || 0).getTime()
            return dateB - dateA
          })
          break
        case 'relevance':
        default:
          // Keep API order
          break
      }
      
      return filtered
    }

    if (useSentenceQuery) {
      extractSearchIntent(trimmedQuery)
        .then((intentRes) => {
          const intent = intentRes.data?.payload
          setIntentData(intent)
          return searchProducts({ q: trimmedQuery, ...commonFilters }).then((res) => ({ res, intent }))
        })
        .then(async ({ res, intent }) => {
          let items = res.data?.items || []
          let count = res.data?.total_count || 0

          if (!count && intent?.keywords?.length) {
            const fallbackQuery = intent.keywords
              .filter((k) => typeof k === 'string' && k.trim())
              .slice(0, 4)
              .join(' ')
            if (fallbackQuery && fallbackQuery.toLowerCase() !== trimmedQuery.toLowerCase()) {
              const fallbackRes = await searchProducts({ q: fallbackQuery, ...commonFilters })
              items = fallbackRes.data?.items || []
              count = fallbackRes.data?.total_count || 0
            }
          }

          if (!count && sortBy !== 'relevance') {
            const retryRes = await searchProducts({ q: trimmedQuery, ...commonFilters, sortBy: 'relevance' })
            items = retryRes.data?.items || []
            count = retryRes.data?.total_count || 0
          }

          const filtered = applyClientFilters(items)
          setResults(filtered)
          setTotalCount(filtered.length)
          setAiAssistedSearch(true)
          logSearchQuery({
            query_text: trimmedQuery,
            intent: intent?.intent || null,
            user_id: getCurrentUserId(),
            session_id: getSessionId(),
            result_count: filtered.length,
          }).catch(() => {})
          requestMascot(trimmedQuery)
        })
        .catch(() => {
          setResults([])
          setTotalCount(0)
          setAiAssistedSearch(false)
        })
        .finally(() => setLoading(false))
    } else {
      searchProducts({ q: trimmedQuery, ...commonFilters })
        .then(async (res) => {
          let items = res.data?.items || []
          let count = res.data?.total_count || 0

          if (!count && sortBy !== 'relevance') {
            const retryRes = await searchProducts({ q: trimmedQuery, ...commonFilters, sortBy: 'relevance' })
            items = retryRes.data?.items || []
            count = retryRes.data?.total_count || 0
          }

          const filtered = applyClientFilters(items)
          setResults(filtered)
          setTotalCount(filtered.length)
          setAiAssistedSearch(false)
          logSearchQuery({
            query_text: trimmedQuery,
            intent: null,
            user_id: getCurrentUserId(),
            session_id: getSessionId(),
            result_count: filtered.length,
          }).catch(() => {})
          if (trimmedQuery.length >= 3) {
            requestMascot(trimmedQuery)
          }
        })
        .catch(() => {
          setResults([])
          setTotalCount(0)
        })
        .finally(() => setLoading(false))
    }
  }, [searchQuery, sortBy, selectedBrands, priceRange, inStock, selectedCategory, minRating, selectedColorTones, selectedStyles, selectedMaterials, selectedMoods])

  const handleSelectProduct = async (productId) => {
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

  const handleBrandToggle = (brand) => {
    setSelectedBrands((prev) =>
      prev.includes(brand) ? prev.filter((b) => b !== brand) : [...prev, brand]
    )
  }

  const searchTips = [
    { label: 'Chair', query: 'chair' },
    { label: 'Sofa', query: 'sofa' },
    { label: 'Bed', query: 'bed' },
    { label: 'Table', query: 'table' },
    { label: 'Cabinet', query: 'cabinet' },
    { label: 'Shelf', query: 'shelf' },
    { label: 'Modern', query: 'modern' },
    { label: 'Wooden', query: 'wood' },
  ]

  const handleTipClick = (query) => {
    navigate(`/search?q=${encodeURIComponent(query)}`)
  }

  if (!searchQuery.trim()) {
    return (
      <main className="hm010-main hm010-main--search">
        <section className="hm010-section" style={{ textAlign: 'center', padding: '60px 40px' }}>
          <h2>Start searching to find products</h2>
          <p style={{ color: '#666', marginBottom: '40px' }}>Use the search bar above to find furniture and home decor items</p>
          
          <div style={{ marginBottom: '40px' }}>
            <h3 style={{ color: '#333', marginBottom: '20px' }}>Popular Searches</h3>
            <div style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '12px',
              justifyContent: 'center',
            }}>
              {searchTips.map((tip) => (
                <button
                  key={tip.query}
                  onClick={() => handleTipClick(tip.query)}
                  style={{
                    padding: '10px 20px',
                    backgroundColor: '#f0f0f0',
                    border: '1px solid #ddd',
                    borderRadius: '20px',
                    cursor: 'pointer',
                    fontSize: '14px',
                    color: '#333',
                    transition: 'all 0.2s',
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.backgroundColor = '#e0e0e0'
                    e.currentTarget.style.borderColor = '#999'
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.backgroundColor = '#f0f0f0'
                    e.currentTarget.style.borderColor = '#ddd'
                  }}
                >
                  {tip.label}
                </button>
              ))}
            </div>
          </div>
        </section>
      </main>
    )
  }

  return (
    <main className="hm010-main hm010-main--search" style={{ display: 'flex' }}>
      {/* Sidebar filters */}
      <aside style={{
        width: '280px',
        padding: '20px',
        borderRight: '1px solid #e0e0e0',
        backgroundColor: '#f9f9f9',
        maxHeight: '100vh',
        overflowY: 'auto',
      }}>
        <h3 style={{ marginTop: 0, marginBottom: '25px', fontSize: '16px', fontWeight: 'bold' }}>Filters</h3>

        {/* SORT */}
        <div style={{ marginBottom: '25px' }}>
          <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Sort</label>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            style={{
              width: '100%',
              padding: '8px',
              border: '1px solid #ccc',
              borderRadius: '4px',
              fontSize: '13px',
            }}
          >
            <option value="relevance">Relevance</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="rating">Top Rated</option>
          </select>
        </div>

        {/* PRICE RANGE */}
        <div style={{ marginBottom: '25px' }}>
          <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Price</label>
          <div style={{ display: 'flex', gap: '8px', marginBottom: '10px' }}>
            <input
              type="number"
              placeholder="Min"
              value={priceRange[0]}
              onChange={(e) => setPriceRange([Math.max(0, parseInt(e.target.value) || 0), priceRange[1]])}
              style={{
                flex: 1,
                padding: '6px',
                border: '1px solid #ccc',
                borderRadius: '4px',
                fontSize: '12px',
              }}
            />
            <input
              type="number"
              placeholder="Max"
              value={priceRange[1]}
              onChange={(e) => setPriceRange([priceRange[0], Math.max(priceRange[0], parseInt(e.target.value) || 100000)])}
              style={{
                flex: 1,
                padding: '6px',
                border: '1px solid #ccc',
                borderRadius: '4px',
                fontSize: '12px',
              }}
            />
          </div>
          <input
            type="range"
            min={minPrice}
            max={maxPrice}
            value={priceRange[1]}
            onChange={(e) => setPriceRange([priceRange[0], parseInt(e.target.value)])}
            style={{ width: '100%' }}
          />
        </div>

        {/* CATEGORIES */}
        {categories.length > 0 && (
          <div style={{ marginBottom: '25px' }}>
            <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Category</label>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              style={{
                width: '100%',
                padding: '8px',
                border: '1px solid #ccc',
                borderRadius: '4px',
                fontSize: '13px',
              }}
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat.id} value={cat.id}>{cat.name}</option>
              ))}
            </select>
          </div>
        )}

        {/* BRAND */}
        {brands.length > 0 && (
          <div style={{ marginBottom: '25px' }}>
            <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Brand</label>
            <div style={{ maxHeight: '200px', overflowY: 'auto' }}>
              {brands.slice(0, 8).map((brand) => (
                <label key={brand} style={{ display: 'flex', alignItems: 'center', marginBottom: '8px', fontSize: '13px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={selectedBrands.includes(brand)}
                    onChange={() => handleBrandToggle(brand)}
                    style={{ marginRight: '8px', cursor: 'pointer' }}
                  />
                  {brand}
                </label>
              ))}
            </div>
          </div>
        )}

        {/* IN STOCK */}
        <div style={{ marginBottom: '25px' }}>
          <label style={{ display: 'flex', alignItems: 'center', fontSize: '13px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={inStock}
              onChange={(e) => setInStock(e.target.checked)}
              style={{ marginRight: '8px', cursor: 'pointer' }}
            />
            In Stock Only
          </label>
        </div>

        {/* RATING FILTER */}
        <div style={{ marginBottom: '25px' }}>
          <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Rating</label>
          {[4, 3, 2, 1].map((stars) => (
            <label key={stars} style={{ display: 'flex', alignItems: 'center', marginBottom: '8px', fontSize: '13px', cursor: 'pointer' }}>
              <input
                type="radio"
                name="rating"
                checked={minRating === stars}
                onChange={() => setMinRating(stars)}
                style={{ marginRight: '8px', cursor: 'pointer' }}
              />
              {'★'.repeat(stars)}{'☆'.repeat(5 - stars)} {stars}+
            </label>
          ))}
        </div>

        {/* COLOR TONE FILTER */}
        {colorTones.length > 0 && (
          <div style={{ marginBottom: '25px' }}>
            <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>🎨 Color Tone</label>
            <div style={{ maxHeight: '180px', overflowY: 'auto' }}>
              {colorTones.slice(0, 8).map((tone) => (
                <label key={tone} style={{ display: 'flex', alignItems: 'center', marginBottom: '8px', fontSize: '13px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={selectedColorTones.includes(tone)}
                    onChange={(e) => {
                      setSelectedColorTones(e.target.checked 
                        ? [...selectedColorTones, tone]
                        : selectedColorTones.filter(t => t !== tone)
                      )
                    }}
                    style={{ marginRight: '8px', cursor: 'pointer' }}
                  />
                  {(() => { const s = String(tone || ''); return s.charAt(0).toUpperCase() + s.slice(1) })()}
                </label>
              ))}
            </div>
          </div>
        )}

        {/* STYLE FILTER */}
        {styles.length > 0 && (
          <div style={{ marginBottom: '25px' }}>
            <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Style</label>
            <div style={{ maxHeight: '180px', overflowY: 'auto' }}>
              {styles.slice(0, 8).map((style) => (
                <label key={style} style={{ display: 'flex', alignItems: 'center', marginBottom: '8px', fontSize: '13px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={selectedStyles.includes(style)}
                    onChange={(e) => {
                      setSelectedStyles(e.target.checked 
                        ? [...selectedStyles, style]
                        : selectedStyles.filter(s => s !== style)
                      )
                    }}
                    style={{ marginRight: '8px', cursor: 'pointer' }}
                  />
                  {style}
                </label>
              ))}
            </div>
          </div>
        )}

        {/* MATERIAL FILTER */}
        {materials.length > 0 && (
          <div style={{ marginBottom: '25px' }}>
            <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Material</label>
            <div style={{ maxHeight: '180px', overflowY: 'auto' }}>
              {materials.slice(0, 8).map((material) => (
                <label key={material} style={{ display: 'flex', alignItems: 'center', marginBottom: '8px', fontSize: '13px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={selectedMaterials.includes(material)}
                    onChange={(e) => {
                      setSelectedMaterials(e.target.checked 
                        ? [...selectedMaterials, material]
                        : selectedMaterials.filter(m => m !== material)
                      )
                    }}
                    style={{ marginRight: '8px', cursor: 'pointer' }}
                  />
                  {material}
                </label>
              ))}
            </div>
          </div>
        )}

        {/* MOOD FILTER */}
        {moods.length > 0 && (
          <div style={{ marginBottom: '25px' }}>
            <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '10px', fontSize: '14px' }}>Mood</label>
            <div style={{ maxHeight: '180px', overflowY: 'auto' }}>
              {moods.slice(0, 8).map((mood) => (
                <label key={mood} style={{ display: 'flex', alignItems: 'center', marginBottom: '8px', fontSize: '13px', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={selectedMoods.includes(mood)}
                    onChange={(e) => {
                      setSelectedMoods(e.target.checked 
                        ? [...selectedMoods, mood]
                        : selectedMoods.filter(m => m !== mood)
                      )
                    }}
                    style={{ marginRight: '8px', cursor: 'pointer' }}
                  />
                  {mood}
                </label>
              ))}
            </div>
          </div>
        )}

        {/* CLEAR FILTERS */}
        <button
          onClick={() => {
            setSortBy('relevance')
            setSelectedBrands([])
            setPriceRange([minPrice, maxPrice])
            setInStock(false)
            setSelectedCategory('')
            setMinRating(0)
            setSelectedColorTones([])
            setSelectedStyles([])
            setSelectedMaterials([])
            setSelectedMoods([])
          }}
          style={{
            width: '100%',
            padding: '10px',
            backgroundColor: '#f0f0f0',
            border: '1px solid #ddd',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '13px',
            fontWeight: 'bold',
          }}
        >
          Clear Filters
        </button>
      </aside>

      {/* Main content */}
      <div style={{ flex: 1 }}>
        {/* Search header */}
        <section style={{
          padding: '20px 30px',
          backgroundColor: '#fff',
          borderBottom: '1px solid #e0e0e0',
        }}>
          <h2 style={{ margin: 0, marginBottom: '5px' }}>
            {totalCount} products for &ldquo;{searchQuery}&rdquo;
          </h2>
          {aiAssistedSearch && intentData && (
            <p style={{ margin: '5px 0 0 0', color: '#0073e6', fontSize: '12px', fontWeight: '500' }}>
              🤖 AI-assisted search: intent={intentData.intent} | categories=[{intentData.categories.join(', ')}]
            </p>
          )}
          {loading && <p style={{ margin: '5px 0 0 0', color: '#666', fontSize: '14px' }}>Loading...</p>}
        </section>

        {/* Results grid */}
        <section style={{
          padding: '30px',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
          gap: '20px',
        }}>
          {results.length === 0 && !loading && (
            <div style={{ gridColumn: '1 / -1', textAlign: 'center', padding: '60px 20px', color: '#999' }}>
              <h3>No products found</h3>
              <p>
                {aiAssistedSearch ? (
                  <>
                    AI search understood: <strong>{intentData?.intent}</strong>
                    <br />
                    Try adjusting filters or use different keywords for better results
                  </>
                ) : (
                  <>Try a different search term or adjust your filters</>
                )}
              </p>
            </div>
          )}

          {results.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              onSelect={handleSelectProduct}
              onAddToCart={onAddToCart}
              trackingContext={searchQuery.trim() || 'search-results'}
            />
          ))}
        </section>
      </div>

      {/* Product detail drawer */}
      <ProductDetailDrawer
        product={selectedProduct}
        loading={detailLoading}
        onClose={() => setSelectedProduct(null)}
        onSelectSimilar={handleSelectProduct}
        onAddToCart={onAddToCart}
      />

      {(mascotData || mascotLoading) && (
        <MascotSticker
          data={mascotData}
          loading={mascotLoading}
          onClose={() => {
            setMascotData(null)
            setMascotLoading(false)
          }}
        />
      )}
    </main>
  )
}
