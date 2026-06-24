import { useEffect, useMemo, useState } from 'react'

import './Home.css'
import { getCategories, getProductDetail, getProducts } from '../services/api'

const fallbackCategories = [
  'Bed', 'Sofa', 'Home Appliances', 'Lighting', 'Curtains', 'Table', 'Mattress',
  'Chair', 'Cushions and Covers', 'Kitchen Tools and Cookware', 'Carpets and Rugs',
  'Tableware and Cutlery', 'Daily Necessities', 'Baby and Kids Items', 'Office Furniture',
  'Outdoor and Travel Goods', 'Gardening Supplies', 'Laundry Supplies', 'Pet Supplies',
  'Beauty and Skin Care', 'Bath and Washroom Items', 'Cleaning Supplies', 'Toilet Items',
  'TV Stand and Living Room Storage', 'Kitchen Storage', 'Kitchen Cabinet', 'Home Decor', 'Bookshelf',
]

const fallbackImageBySlug = {
  bed: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Furniture/Bed/bed.png',
  sofa: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Furniture/Sofa/sofa.png',
  'home-appliances': 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Everyday%20Essentials/Home%20Appliances/home-appliances.png',
  lighting: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Home%20Decor/Lighting/lighting.png',
  curtains: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Home%20Decor/Curtains/curtains.png',
  table: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Furniture/Table/table.png',
  mattress: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Sleep%20%26%20Comfort/Mattress/mattress.png',
}

const inlineCategoryFallback = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><rect width='100%' height='100%' fill='%23ececec'/><text x='50%' y='50%' text-anchor='middle' dominant-baseline='middle' fill='%23777777' font-size='24' font-family='Arial'>Category</text></svg>"
const inlineProductFallback = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='640' height='480'><rect width='100%' height='100%' fill='%23f2f2f2'/><text x='50%' y='50%' text-anchor='middle' dominant-baseline='middle' fill='%23808080' font-size='28' font-family='Arial'>No Image</text></svg>"

const heroSlides = [
  'A sofa designed for your everyday comfort.',
  'Smart furniture that fits your modern lifestyle.',
  'Bring warmth home with timeless interior pieces.',
]

function getCategoryThumb(category) {
  return category.thumbnail_url || fallbackImageBySlug[category.slug] || inlineCategoryFallback
}

function currencyFormat(value, currency = 'INR') {
  const numeric = Number(value || 0)
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(numeric)
}

function ProductCard({ product, onSelect }) {
  return (
    <article className="hm010-product-card hm010-product-card-clickable" onClick={() => onSelect(product.id)}>
      <img
        className="hm010-product-image"
        src={product.primary_image_url || inlineProductFallback}
        onError={(e) => {
          e.currentTarget.onerror = null
          e.currentTarget.src = inlineProductFallback
        }}
        alt={product.title}
        loading="lazy"
      />
      <p className="hm010-product-name">{product.title}</p>
      <div className="hm010-product-row">
        <strong>{currencyFormat(product.price, product.currency)}</strong>
        <button type="button" className="hm010-cart-btn" aria-label="Add to cart">Cart</button>
      </div>
    </article>
  )
}

function ProductDetailDrawer({ product, loading, onClose, onSelectSimilar }) {
  return (
    <aside className={`hm010-drawer ${product || loading ? 'is-open' : ''}`} aria-hidden={!product && !loading}>
      <div className="hm010-drawer-head">
        <h3>Product Details</h3>
        <button type="button" onClick={onClose} className="hm010-drawer-close">X</button>
      </div>

      {loading && <p className="hm010-drawer-loading">Loading product details...</p>}

      {!loading && !product && <p className="hm010-drawer-loading">Select a product to view details.</p>}

      {!loading && product && (
        <div className="hm010-drawer-body">
          <img
            className="hm010-drawer-hero"
            src={product.images?.[0]?.image_url || product.primary_image_url || inlineProductFallback}
            onError={(e) => {
              e.currentTarget.onerror = null
              e.currentTarget.src = inlineProductFallback
            }}
            alt={product.title}
          />

          <h4>{product.title}</h4>
          <p className="hm010-drawer-price">{currencyFormat(product.price, product.currency)}</p>
          {product.short_description && <p>{product.short_description}</p>}
          {product.description && <p className="hm010-drawer-description">{product.description}</p>}

          <div className="hm010-drawer-meta">
            <span>Category: {product.category_name || '-'}</span>
            <span>Brand: {product.brand || '-'}</span>
            <span>Stock: {product.stock_qty}</span>
            <span>Rating: {product.rating_avg} ({product.rating_count})</span>
          </div>

          <div className="hm010-similar-wrap">
            <h5>Similar Products</h5>
            {!product.similar_products?.length && <p className="hm010-similar-empty">No similar products available.</p>}
            <div className="hm010-similar-list">
              {(product.similar_products || []).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className="hm010-similar-item"
                  onClick={() => onSelectSimilar(item.id)}
                >
                  <img
                    src={item.image_url || inlineProductFallback}
                    onError={(e) => {
                      e.currentTarget.onerror = null
                      e.currentTarget.src = inlineProductFallback
                    }}
                    alt={item.title}
                    loading="lazy"
                  />
                  <span>{item.title}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </aside>
  )
}

function ProductListModal({ isOpen, selectedCategory, categories, onClose, onSelectProduct, onCategorySelect, onSelectSimilar }) {
  const [categoryProducts, setCategoryProducts] = useState([])
  const [categoryTotalCount, setCategoryTotalCount] = useState(0)
  const [offset, setOffset] = useState(0)
  const [productsLoading, setProductsLoading] = useState(false)

  const pageSize = 20

  // Load products when category selected or offset changes
  useEffect(() => {
    if (!isOpen || !selectedCategory?.slug) {
      return
    }

    let isMounted = true
    setProductsLoading(true)

    const loadProducts = async () => {
      try {
        const res = await getProducts({
          categorySlug: selectedCategory.slug,
          limit: pageSize,
          offset,
        })
        if (isMounted) {
          setCategoryProducts(res.data?.items || [])
          setCategoryTotalCount(res.data?.total_count || 0)
        }
      } catch {
        if (isMounted) {
          setCategoryProducts([])
          setCategoryTotalCount(0)
        }
      } finally {
        if (isMounted) {
          setProductsLoading(false)
        }
      }
    }

    loadProducts()

    return () => {
      isMounted = false
    }
  }, [isOpen, selectedCategory, offset])

  const hasPrev = offset > 0
  const hasNext = offset + pageSize < categoryTotalCount

  const handleCategoryClick = (category) => {
    onCategorySelect(category)
    setOffset(0)
  }

  return (
    <>
      {isOpen && <div className="hm010-modal-overlay" onClick={onClose}></div>}
      <div className={`hm010-modal ${isOpen ? 'is-open' : ''}`}>
        <button type="button" className="hm010-modal-close" onClick={onClose}>X</button>

        {selectedCategory && (
          <div className="hm010-modal-content">
            {/* Product Grid Section */}
            <div className="hm010-modal-products">
              <div className="hm010-section-header">
                <h2>Products in {selectedCategory.title}</h2>
                <div className="hm010-reel-controls">
                  <button type="button" disabled={!hasPrev} onClick={() => setOffset((prev) => Math.max(0, prev - pageSize))}>Prev</button>
                  <button type="button" disabled={!hasNext} onClick={() => setOffset((prev) => prev + pageSize)}>Next</button>
                </div>
              </div>

              {productsLoading && <p className="hm010-loading">Loading products...</p>}
              {!productsLoading && categoryProducts.length === 0 && <p className="hm010-loading">No products found in this category.</p>}

              {!productsLoading && categoryProducts.length > 0 && (
                <>
                  <div className="hm010-product-grid">
                    {categoryProducts.map((product) => (
                      <ProductCard key={product.id} product={product} onSelect={onSelectProduct} />
                    ))}
                  </div>
                  <p className="hm010-pagination-status">
                    Showing {Math.min(offset + 1, categoryTotalCount)} to {Math.min(offset + pageSize, categoryTotalCount)} of {categoryTotalCount}
                  </p>
                </>
              )}
            </div>

            {/* Categories Section at Bottom */}
            <section className="hm010-modal-categories">
              <h3>Select Another Category</h3>
              <div className="hm010-category-grid">
                {categories.map((category) => (
                  <article
                    key={category.key}
                    className={`hm010-category-card hm010-category-clickable ${selectedCategory?.key === category.key ? 'is-active' : ''}`}
                    onClick={() => handleCategoryClick(category)}
                  >
                    <img
                      className="hm010-category-icon"
                      src={getCategoryThumb(category)}
                      onError={(e) => {
                        e.currentTarget.onerror = null
                        e.currentTarget.src = inlineCategoryFallback
                      }}
                      alt={category.title}
                      loading="lazy"
                    />
                    <p>{category.title}</p>
                    {category.parentName && <small>{category.parentName}</small>}
                  </article>
                ))}
              </div>
            </section>
          </div>
        )}
      </div>
    </>
  )
}

export default function Home({ onLogout, onOpenAuth }) {
  const [categoryItems, setCategoryItems] = useState([])
  const [allProducts, setAllProducts] = useState([])
  const [homeProductsLoading, setHomeProductsLoading] = useState(true)
  const [currentSlide, setCurrentSlide] = useState(0)
  const [showProductList, setShowProductList] = useState(false)
  const [selectedCategoryForModal, setSelectedCategoryForModal] = useState(null)
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)

  // Load categories on mount
  useEffect(() => {
    let isMounted = true

    const loadCategories = async () => {
      try {
        const res = await getCategories()
        if (isMounted) {
          setCategoryItems(res.data?.items || [])
        }
      } catch {
        if (isMounted) {
          setCategoryItems([])
        }
      }
    }

    loadCategories()
    return () => {
      isMounted = false
    }
  }, [])

  // Auto-rotate hero carousel every 4 seconds.
  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentSlide((prev) => (prev + 1) % heroSlides.length)
    }, 4000)

    return () => clearInterval(timer)
  }, [])

  // Load all products (for featured + recommended sections)
  useEffect(() => {
    let isMounted = true

    const loadAllProducts = async () => {
      try {
        const res = await getProducts({ limit: 50, offset: 0 })
        if (isMounted) {
          setAllProducts(res.data?.items || [])
        }
      } catch {
        if (isMounted) {
          setAllProducts([])
        }
      } finally {
        if (isMounted) {
          setHomeProductsLoading(false)
        }
      }
    }

    loadAllProducts()
    return () => {
      isMounted = false
    }
  }, [])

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

  const handleCategoryClick = (category) => {
    setSelectedCategoryForModal(category)
    setShowProductList(true)
  }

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

  const handleCloseModal = () => {
    setShowProductList(false)
    setSelectedProduct(null)
  }

  const featuredProducts = allProducts.filter((p) => p.is_featured).slice(0, 5)
  const recommendedProducts = allProducts.filter((p) => !p.is_featured).slice(0, 5)

  const goToPrevSlide = () => {
    setCurrentSlide((prev) => (prev - 1 + heroSlides.length) % heroSlides.length)
  }

  const goToNextSlide = () => {
    setCurrentSlide((prev) => (prev + 1) % heroSlides.length)
  }

  return (
    <div className="hm010-page">
      <header className="hm010-header">
        <div className="hm010-brand-wrap">
          <div className="hm010-logo">HD</div>
          <h1>HomeDeco</h1>
        </div>

        <div className="hm010-search-wrap">
          <input type="text" placeholder="Search" aria-label="Search products" />
        </div>

        <div className="hm010-actions">
          <button type="button">Wish</button>
          <button type="button">Cart</button>
          <button type="button">Global</button>
          <button type="button" onClick={onOpenAuth}>Sign in/Register</button>
          <button type="button" onClick={onLogout}>Sign out</button>
        </div>
      </header>

      <div className="hm010-subheader">
        <button type="button" className="hm010-category-menu">Categories</button>
      </div>

      <main className="hm010-main">
        <section className="hm010-section">
          <div className="hm010-hero" aria-label="Home hero carousel">
            <button type="button" className="hm010-nav-btn" onClick={goToPrevSlide} aria-label="Previous slide">&lt;</button>
            <div className="hm010-hero-content">
              <p>{heroSlides[currentSlide]}</p>
            </div>
            <button type="button" className="hm010-nav-btn" onClick={goToNextSlide} aria-label="Next slide">&gt;</button>
          </div>
          <div className="hm010-dots" aria-label="Carousel indicators">
            {heroSlides.map((slideText, index) => (
              <span
                key={slideText}
                role="button"
                tabIndex={0}
                aria-label={`Go to slide ${index + 1}`}
                className={index === currentSlide ? 'is-active' : ''}
                onClick={() => setCurrentSlide(index)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    setCurrentSlide(index)
                  }
                }}
              />
            ))}
          </div>
        </section>

        {/* SECTION 1: CATEGORIES */}
        <section className="hm010-section">
          <h2>Category</h2>
          <div className="hm010-category-grid">
            {categories.map((category) => (
              <article
                key={category.key}
                className="hm010-category-card hm010-category-clickable"
                onClick={() => handleCategoryClick(category)}
              >
                <img
                  className="hm010-category-icon"
                  src={getCategoryThumb(category)}
                  onError={(e) => {
                    e.currentTarget.onerror = null
                    e.currentTarget.src = inlineCategoryFallback
                  }}
                  alt={category.title}
                  loading="lazy"
                />
                <p>{category.title}</p>
                {category.parentName && <small>{category.parentName}</small>}
              </article>
            ))}
          </div>
        </section>

        {/* SECTION 2: FEATURED ITEMS */}
        <section className="hm010-section">
          <div className="hm010-section-header">
            <h2>Featured Items</h2>
            <div className="hm010-reel-controls">
              <button type="button" aria-label="Previous featured products">&lt;</button>
              <button type="button" aria-label="Next featured products">&gt;</button>
            </div>
          </div>
          {featuredProducts.length > 0 ? (
            <div className="hm010-recommended-row">
              {featuredProducts.map((product) => (
                <ProductCard key={product.id} product={product} onSelect={handleSelectProduct} />
              ))}
            </div>
          ) : homeProductsLoading ? (
            <p className="hm010-loading">Loading featured items...</p>
          ) : (
            <p className="hm010-loading">No featured items right now.</p>
          )}
        </section>

        {/* SECTION 3: RECOMMENDED PRODUCTS */}
        <section className="hm010-section">
          <div className="hm010-section-header">
            <h2>Products recommended for you</h2>
            <div className="hm010-reel-controls">
              <button type="button" aria-label="Previous recommendations">&lt;</button>
              <button type="button" aria-label="Next recommendations">&gt;</button>
            </div>
          </div>
          {recommendedProducts.length > 0 ? (
            <div className="hm010-recommended-row">
              {recommendedProducts.map((product) => (
                <ProductCard key={product.id} product={product} onSelect={handleSelectProduct} />
              ))}
            </div>
          ) : homeProductsLoading ? (
            <p className="hm010-loading">Loading recommended products...</p>
          ) : (
            <p className="hm010-loading">No recommended products right now.</p>
          )}
        </section>
      </main>

      {/* PRODUCT LIST MODAL - OVERLAYS HOME SCREEN */}
      <ProductListModal
        isOpen={showProductList}
        selectedCategory={selectedCategoryForModal}
        categories={categories}
        onClose={handleCloseModal}
        onSelectProduct={handleSelectProduct}
        onCategorySelect={(category) => setSelectedCategoryForModal(category)}
        onSelectSimilar={handleSelectProduct}
      />

      {/* PRODUCT DETAIL DRAWER - SLIDES FROM RIGHT */}
      <ProductDetailDrawer
        product={selectedProduct}
        loading={detailLoading}
        onClose={() => setSelectedProduct(null)}
        onSelectSimilar={handleSelectProduct}
      />

      <footer className="hm010-footer">
        <div className="hm010-footer-columns">
          <div>
            <h3>Guide</h3>
            <p>Membership</p>
            <p>Shipping</p>
            <p>Product Advice</p>
            <p>Payments</p>
          </div>
          <div>
            <h3>Customer Support</h3>
            <p>Contact Us</p>
            <p>FAQ</p>
          </div>
        </div>
        <p className="hm010-legal">Copyright 2026 Company, Inc. All Rights Reserved</p>
      </footer>
    </div>
  )
}
