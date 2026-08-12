import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams, useLocation } from 'react-router-dom'
import './Home.css'
import {
  getCategories,
  getProductDetail,
  getProducts,
  getSearchFilters,
} from '../services/api'
import {
  fallbackCategories,
  inlineCategoryFallback,
  getCategoryThumb,
  fetchCategoryImageSignedUrls,
  ProductCard,
  ProductDetailDrawer,
} from '../utils/productHelpers'

const PAGE_SIZE = 20

export default function CategoryPage({ onAddToCart }) {
  const { slug } = useParams()
  const navigate = useNavigate()
  const location = useLocation()

  const [categoryItems, setCategoryItems] = useState([])
  const [products, setProducts] = useState([])
  const [totalCount, setTotalCount] = useState(0)
  const [offset, setOffset] = useState(0)
  const [productsLoading, setProductsLoading] = useState(true)
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  // Filter states
  const [sortBy, setSortBy] = useState('relevance')
  const [brands, setBrands] = useState([])
  const [selectedBrands, setSelectedBrands] = useState([])
  const [minPrice, setMinPrice] = useState(0)
  const [maxPrice, setMaxPrice] = useState(100000)
  const [priceRange, setPriceRange] = useState([0, 100000])
  const [inStock, setInStock] = useState(false)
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

  // Load categories for the sub-category navigation row
  useEffect(() => {
    let isMounted = true
    const loadCategories = async () => {
      try {
        const res = await getCategories()
        if (isMounted) {
          const items = res.data?.items || []
          setCategoryItems(items)
          
          // Fetch signed URLs for all category images and trigger re-render
          const filenames = [
            'care-clean.png', 'dream-space.png', 'lounge-living.png', 'sit-relax.png', 'work-dine.png',
            'bright-living.png', 'style-decor.png', 'cook-serve.png', 'smart-kitchens.png',
            'festive-picks.png', 'garden-patio.png', 'pet-essentials.png', 'cozy-fabrics.png',
            'light-control.png', 'organize-lite.png'
          ]
          await fetchCategoryImageSignedUrls(filenames)
          // Force re-render so getCategoryThumb() picks up newly cached signed URLs
          if (isMounted) setCategoryItems((prev) => [...prev])
        }
      } catch (error) {
        if (isMounted) {
          console.error('Error loading categories:', error)
          setCategoryItems([])
        }
      }
    }
    loadCategories()
    return () => { isMounted = false }
  }, [])

  // Load filter options
  useEffect(() => {
    getSearchFilters()
      .then((res) => {
        if (res.data?.brands) setBrands(res.data.brands)
        if (res.data?.price_range) {
          setMinPrice(res.data.price_range.min)
          setMaxPrice(res.data.price_range.max)
          setPriceRange([res.data.price_range.min, res.data.price_range.max])
        }
        // Load AI-based facets
        // Normalize facets to plain strings (backend may return {label,count} objects or strings)
        const toStrings = (arr) => (arr || []).map((f) => (typeof f === 'object' ? f.label || String(f) : f)).filter(Boolean)
        if (res.data?.color_tones) setColorTones(toStrings(res.data.color_tones))
        if (res.data?.styles) setStyles(toStrings(res.data.styles))
        if (res.data?.materials) setMaterials(toStrings(res.data.materials))
        if (res.data?.moods) setMoods(toStrings(res.data.moods))
      })
      .catch(() => {})
  }, [])

  // Reset offset + scroll to top when navigating to a different category
  useEffect(() => {
    setOffset(0)
    setProducts([])
    setSelectedProduct(null)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [slug])

  // Load products for the current slug + offset with filters
  useEffect(() => {
    let isMounted = true
    setProductsLoading(true)
    getProducts({ categorySlug: slug, limit: PAGE_SIZE, offset })
      .then((res) => {
        if (isMounted) {
          let items = res.data?.items || []
          
          // Client-side filtering by price
          items = items.filter((p) => p.price >= priceRange[0] && p.price <= priceRange[1])
          
          // Client-side filtering by brand
          if (selectedBrands.length > 0) {
            items = items.filter((p) => selectedBrands.includes(p.brand))
          }
          
          // Client-side filtering by rating
          if (minRating > 0) {
            items = items.filter((p) => Number(p.rating_avg || 0) >= minRating)
          }
          
          // Client-side filtering by in-stock
          if (inStock) {
            items = items.filter((p) => p.in_stock)
          }
          
          // Apply AI-based facet filters
          if (selectedColorTones.length > 0) {
            items = items.filter((p) => {
              const combined = `${p.title || ''} ${p.short_description || ''} ${p.brand || ''}`.toLowerCase()
              return selectedColorTones.some((tone) => combined.includes(tone.toLowerCase()))
            })
          }
          if (selectedStyles.length > 0) {
            items = items.filter((p) => {
              const combined = `${p.title || ''} ${p.short_description || ''}`.toLowerCase()
              return selectedStyles.some((style) => combined.includes(style.toLowerCase()))
            })
          }
          if (selectedMaterials.length > 0) {
            items = items.filter((p) => {
              const combined = `${p.title || ''} ${p.short_description || ''}`.toLowerCase()
              return selectedMaterials.some((mat) => combined.includes(mat.toLowerCase()))
            })
          }
          if (selectedMoods.length > 0) {
            items = items.filter((p) => {
              const combined = `${p.title || ''} ${p.short_description || ''}`.toLowerCase()
              return selectedMoods.some((mood) => combined.includes(mood.toLowerCase()))
            })
          }
          
          // Client-side sorting
          if (sortBy === 'price_asc') {
            items.sort((a, b) => a.price - b.price)
          } else if (sortBy === 'price_desc') {
            items.sort((a, b) => b.price - a.price)
          } else if (sortBy === 'rating') {
            items.sort((a, b) => (b.rating || 0) - (a.rating || 0))
          }
          
          setProducts(items)
          setTotalCount(items.length)
        }
      })
      .catch(() => { if (isMounted) { setProducts([]); setTotalCount(0) } })
      .finally(() => { if (isMounted) setProductsLoading(false) })
    return () => { isMounted = false }
  }, [slug, offset, sortBy, selectedBrands, priceRange, inStock, minRating, selectedColorTones, selectedStyles, selectedMaterials, selectedMoods])

  const categories = useMemo(() => {
    if (!categoryItems.length) {
      return fallbackCategories.map((name) => ({
        key: name,
        title: name,
        parentName: '',
        slug: name.toLowerCase().replace(/\s+/g, '-'),
      }))
    }
    return categoryItems.flatMap((parent) => {
      const children = parent.sub_categories || []
      if (!children.length) {
        return [{
          key: `${parent.slug}-root`,
          title: parent.name,
          parentName: parent.name,
          slug: parent.slug,
          thumbnail_url: parent.thumbnail_url || null,
        }]
      }
      return children.map((child) => ({
        key: `${parent.slug}-${child.slug}`,
        title: child.name,
        parentName: parent.name,
        slug: child.slug,
        thumbnail_url: child.thumbnail_url || null,
      }))
    })
  }, [categoryItems])

  const currentCategory = categories.find((c) => c.slug === slug)
  // Use route state (passed from Home) as fast fallback while categories load
  const categoryTitle = currentCategory?.title || location.state?.categoryTitle || slug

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

  const handleCategoryChipClick = (cat) => {
    navigate(`/category/${cat.slug}`, { state: { categoryTitle: cat.title } })
  }

  const handleBrandToggle = (brand) => {
    setSelectedBrands((prev) =>
      prev.includes(brand) ? prev.filter((b) => b !== brand) : [...prev, brand]
    )
  }

  const handleClearFilters = () => {
    setSortBy('relevance')
    setSelectedBrands([])
    setPriceRange([minPrice, maxPrice])
    setInStock(false)
    setMinRating(0)
    setSelectedColorTones([])
    setSelectedStyles([])
    setSelectedMaterials([])
    setSelectedMoods([])
  }

  const hasPrev = offset > 0
  const hasNext = offset + PAGE_SIZE < totalCount
  const from = Math.min(offset + 1, totalCount)
  const to = Math.min(offset + PAGE_SIZE, totalCount)

  const getColorToneSwatch = (tone) => {
    const t = String(tone || '').toLowerCase()
    if (t.includes('white')) return '#f6f6f6'
    if (t.includes('black')) return '#121212'
    if (t.includes('grey') || t.includes('gray')) return '#9aa0a6'
    if (t.includes('beige')) return '#d9c4a6'
    if (t.includes('brown')) return '#8b5a3c'
    if (t.includes('ivory')) return '#f8f4e3'
    if (t.includes('red')) return '#c53a3a'
    if (t.includes('orange')) return '#ee8b3a'
    if (t.includes('yellow')) return '#e6c238'
    if (t.includes('green')) return '#5b8f64'
    if (t.includes('blue')) return '#4d78b3'
    if (t.includes('purple')) return '#8862b3'
    if (t.includes('pink')) return '#d38aa1'
    if (t.includes('light')) return '#d5d5d5'
    if (t.includes('dark')) return '#525252'
    return '#b9b9b9'
  }

  return (
    <>
      <main className="hm010-main">
        {/* BREADCRUMB: Products > Category */}
        <nav className="hm010-breadcrumb" aria-label="Breadcrumb">
          <button
            type="button"
            className="hm010-breadcrumb-link"
            onClick={() => navigate('/')}
          >
            Products
          </button>
          <span className="hm010-breadcrumb-sep">&rsaquo;</span>
          <span className="hm010-breadcrumb-current">{categoryTitle}</span>
        </nav>

        {/* PAGE HEADING */}
        <h1 className="hm010-cat-title">{categoryTitle}</h1>

        {/* SUB-CATEGORY CHIPS — horizontal scroll row like IKEA */}
        <div className="hm010-subcat-row" role="navigation" aria-label="Browse categories">
          {categories.map((cat) => (
            <button
              key={cat.key}
              type="button"
              className={`hm010-subcat-chip${cat.slug === slug ? ' is-active' : ''}`}
              onClick={() => handleCategoryChipClick(cat)}
            >
              <img
                src={getCategoryThumb(cat)}
                onError={(e) => {
                  e.currentTarget.onerror = null
                  e.currentTarget.src = inlineCategoryFallback
                }}
                alt={cat.title}
                loading="lazy"
              />
              <span>{cat.title}</span>
            </button>
          ))}
        </div>

        {/* FILTERS + PRODUCTS LAYOUT */}
        <div style={{ display: 'flex' }}>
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

            {/* COLOR PANEL */}
            {colorTones.length > 0 && (
              <div style={{ marginBottom: '25px' }}>
                <label style={{ display: 'block', fontWeight: 'bold', marginBottom: '12px', fontSize: '14px' }}>Color</label>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: '10px 8px' }}>
                  {colorTones.slice(0, 20).map((tone) => {
                    const isSelected = selectedColorTones.includes(tone)
                    const swatch = getColorToneSwatch(tone)
                    const displayTone = (() => {
                      const s = String(tone || '')
                      return s.charAt(0).toUpperCase() + s.slice(1)
                    })()
                    return (
                      <label
                        key={tone}
                        title={displayTone}
                        style={{
                          display: 'flex',
                          flexDirection: 'column',
                          alignItems: 'center',
                          gap: '4px',
                          fontSize: '11px',
                          lineHeight: 1.15,
                          color: '#444',
                          cursor: 'pointer',
                          textAlign: 'center',
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={(e) => {
                            setSelectedColorTones(e.target.checked
                              ? [...selectedColorTones, tone]
                              : selectedColorTones.filter((t) => t !== tone)
                            )
                          }}
                          style={{ display: 'none' }}
                        />
                        <span
                          style={{
                            width: '24px',
                            height: '24px',
                            borderRadius: '50%',
                            backgroundColor: swatch,
                            border: isSelected ? '2px solid #111' : '1px solid #cbcbcb',
                            boxShadow: isSelected
                              ? '0 0 0 2px #f2f2f2'
                              : 'inset 0 0 0 1px rgba(255,255,255,0.7)',
                          }}
                        />
                        <span style={{ wordBreak: 'break-word' }}>{displayTone}</span>
                      </label>
                    )
                  })}
                </div>
              </div>
            )}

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
              onClick={handleClearFilters}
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

          {/* PRODUCT GRID */}
          <section style={{ flex: 1 }}>
            <div style={{
              padding: '20px 30px',
              backgroundColor: '#fff',
              borderBottom: '1px solid #e0e0e0',
            }}>
              <h2 style={{ margin: 0, marginBottom: '5px' }}>
                {productsLoading
                  ? 'Loading...'
                  : `${totalCount} product${totalCount !== 1 ? 's' : ''}`}
              </h2>
            </div>

            {productsLoading && (
              <p style={{ padding: '30px', textAlign: 'center', color: '#666' }}>Loading products...</p>
            )}

            {!productsLoading && products.length === 0 && (
              <p style={{ padding: '30px', textAlign: 'center', color: '#999' }}>No products found with selected filters.</p>
            )}

            {!productsLoading && products.length > 0 && (
              <div style={{
                padding: '30px',
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
                gap: '20px',
              }}>
                {products.map((p) => (
                  <ProductCard
                    key={p.id}
                    product={p}
                    onSelect={handleSelectProduct}
                    onAddToCart={onAddToCart}
                    trackingContext={categoryTitle || slug || 'category-page'}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      </main>

      {/* Product detail drawer — slides in from the right */}
      <ProductDetailDrawer
        product={selectedProduct}
        loading={detailLoading}
        onClose={() => setSelectedProduct(null)}
        onSelectSimilar={handleSelectProduct}
        onAddToCart={onAddToCart}
      />
    </>
  )
}
