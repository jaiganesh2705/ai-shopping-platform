// Shared product helpers, constants, and UI components used by Home and CategoryPage

export const fallbackCategories = [
  'Bed', 'Sofa', 'Home Appliances', 'Lighting', 'Curtains', 'Table', 'Mattress',
  'Chair', 'Cushions and Covers', 'Kitchen Tools and Cookware', 'Carpets and Rugs',
  'Tableware and Cutlery', 'Daily Necessities', 'Baby and Kids Items', 'Office Furniture',
  'Outdoor and Travel Goods', 'Gardening Supplies', 'Laundry Supplies', 'Pet Supplies',
  'Beauty and Skin Care', 'Bath and Washroom Items', 'Cleaning Supplies', 'Toilet Items',
  'TV Stand and Living Room Storage', 'Kitchen Storage', 'Kitchen Cabinet', 'Home Decor', 'Bookshelf',
]

export const fallbackImageBySlug = {
  bed: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Furniture/Bed/bed.png',
  sofa: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Furniture/Sofa/sofa.png',
  'home-appliances': 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Everyday%20Essentials/Home%20Appliances/home-appliances.png',
  lighting: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Home%20Decor/Lighting/lighting.png',
  curtains: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Home%20Decor/Curtains/curtains.png',
  table: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Furniture/Table/table.png',
  mattress: 'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Sleep%20%26%20Comfort/Mattress/mattress.png',
}

export const inlineCategoryFallback = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><rect width='100%' height='100%' fill='%23ececec'/><text x='50%' y='50%' text-anchor='middle' dominant-baseline='middle' fill='%23777777' font-size='24' font-family='Arial'>Category</text></svg>"
export const inlineProductFallback = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='640' height='480'><rect width='100%' height='100%' fill='%23f2f2f2'/><text x='50%' y='50%' text-anchor='middle' dominant-baseline='middle' fill='%23808080' font-size='28' font-family='Arial'>No Image</text></svg>"

export function getCategoryThumb(category) {
  return category.thumbnail_url || fallbackImageBySlug[category.slug] || inlineCategoryFallback
}

export function currencyFormat(value, currency = 'INR') {
  const numeric = Number(value || 0)
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency,
    maximumFractionDigits: 0,
  }).format(numeric)
}

export function ProductCard({ product, onSelect }) {
  return (
    <article
      className="hm010-product-card hm010-product-card-clickable"
      role="button"
      tabIndex={0}
      onClick={() => onSelect(product.id)}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          onSelect(product.id)
        }
      }}
    >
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
        <button
          type="button"
          className="hm010-cart-btn"
          aria-label="Add to cart"
          onClick={(event) => event.stopPropagation()}
        >
          Cart
        </button>
      </div>
    </article>
  )
}

export function ProductDetailDrawer({ product, loading, onClose, onSelectSimilar }) {
  return (
    <aside className={`hm010-drawer ${product || loading ? 'is-open' : ''}`} aria-hidden={!product && !loading}>
      <div className="hm010-drawer-head">
        <h3>Product Details</h3>
        <button type="button" onClick={onClose} className="hm010-drawer-close">✕</button>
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
            {!product.similar_products?.length && (
              <p className="hm010-similar-empty">No similar products available.</p>
            )}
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
