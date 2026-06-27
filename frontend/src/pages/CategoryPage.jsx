import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams, useLocation } from 'react-router-dom'
import './Home.css'
import { getCategories, getProductDetail, getProducts } from '../services/api'
import {
  fallbackCategories,
  inlineCategoryFallback,
  getCategoryThumb,
  ProductCard,
  ProductDetailDrawer,
} from '../utils/productHelpers'

const PAGE_SIZE = 20

export default function CategoryPage() {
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

  // Load categories for the sub-category navigation row
  useEffect(() => {
    let isMounted = true
    getCategories()
      .then((res) => { if (isMounted) setCategoryItems(res.data?.items || []) })
      .catch(() => { if (isMounted) setCategoryItems([]) })
    return () => { isMounted = false }
  }, [])

  // Reset offset + scroll to top when navigating to a different category
  useEffect(() => {
    setOffset(0)
    setProducts([])
    setSelectedProduct(null)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [slug])

  // Load products for the current slug + offset
  useEffect(() => {
    let isMounted = true
    setProductsLoading(true)
    getProducts({ categorySlug: slug, limit: PAGE_SIZE, offset })
      .then((res) => {
        if (isMounted) {
          setProducts(res.data?.items || [])
          setTotalCount(res.data?.total_count || 0)
        }
      })
      .catch(() => { if (isMounted) { setProducts([]); setTotalCount(0) } })
      .finally(() => { if (isMounted) setProductsLoading(false) })
    return () => { isMounted = false }
  }, [slug, offset])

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

  const hasPrev = offset > 0
  const hasNext = offset + PAGE_SIZE < totalCount
  const from = Math.min(offset + 1, totalCount)
  const to = Math.min(offset + PAGE_SIZE, totalCount)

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

        {/* PRODUCT GRID */}
        <section className="hm010-section">
          <div className="hm010-section-header">
            <h2>
              {productsLoading
                ? 'Loading...'
                : `${totalCount} product${totalCount !== 1 ? 's' : ''}`}
            </h2>
            <div className="hm010-reel-controls">
              <button
                type="button"
                disabled={!hasPrev}
                onClick={() => setOffset((p) => Math.max(0, p - PAGE_SIZE))}
              >
                Prev
              </button>
              <button
                type="button"
                disabled={!hasNext}
                onClick={() => setOffset((p) => p + PAGE_SIZE)}
              >
                Next
              </button>
            </div>
          </div>

          {productsLoading && <p className="hm010-loading">Loading products...</p>}

          {!productsLoading && products.length === 0 && (
            <p className="hm010-loading">No products found in this category.</p>
          )}

          {!productsLoading && products.length > 0 && (
            <>
              <div className="hm010-product-grid">
                {products.map((p) => (
                  <ProductCard key={p.id} product={p} onSelect={handleSelectProduct} />
                ))}
              </div>
              <p className="hm010-pagination-status">
                Showing {from}–{to} of {totalCount}
              </p>
            </>
          )}
        </section>
      </main>

      {/* Product detail drawer — slides in from the right */}
      <ProductDetailDrawer
        product={selectedProduct}
        loading={detailLoading}
        onClose={() => setSelectedProduct(null)}
        onSelectSimilar={handleSelectProduct}
      />
    </>
  )
}
