import { useEffect, useMemo, useState } from 'react'

import './Home.css'
import { getCategories } from '../services/api'

const fallbackCategories = [
  'Bed', 'Sofa', 'Home Appliances', 'Lighting', 'Curtains', 'Table', 'Mattress',
  'Chair', 'Cushions and Covers', 'Kitchen Tools and Cookware', 'Carpets and Rugs',
  'Tableware and Cutlery', 'Daily Necessities', 'Baby and Kids Items', 'Office Furniture',
  'Outdoor and Travel Goods', 'Gardening Supplies', 'Laundry Supplies', 'Pet Supplies',
  'Beauty and Skin Care', 'Bath and Washroom Items', 'Cleaning Supplies', 'Toilet Items',
  'TV Stand and Living Room Storage', 'Kitchen Storage', 'Kitchen Cabinet', 'Home Decor', 'Bookshelf'
]

const recommendedProducts = Array.from({ length: 5 }, (_, index) => ({
  id: `rec-${index + 1}`,
  name: 'Comfort Design Chair',
  price: '$2000'
}))

const tabProducts = Array.from({ length: 15 }, (_, index) => ({
  id: `tab-${index + 1}`,
  name: 'Modern Chair',
  price: '$2000'
}))

const articles = [
  'Gardening Feature',
  'Travel Feature',
  'Cookware Feature',
  'Home Storage Feature',
  'Kitchen Feature',
  'Furniture Feature'
]

function ProductCard({ product }) {
  return (
    <article className="hm010-product-card">
      <div className="hm010-product-image" aria-hidden="true" />
      <p className="hm010-product-name">{product.name}</p>
      <div className="hm010-product-row">
        <strong>{product.price}</strong>
        <button type="button" className="hm010-cart-btn" aria-label="Add to cart">Cart</button>
      </div>
    </article>
  )
}

export default function Home({ onLogout, onOpenAuth }) {
  const [categoryItems, setCategoryItems] = useState([])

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

  const categories = useMemo(() => {
    if (!categoryItems.length) {
      return fallbackCategories.map((name) => ({
        key: name,
        title: name,
        subTitle: '',
      }))
    }

    return categoryItems.flatMap((parent) => {
      const children = parent.sub_categories || []
      if (!children.length) {
        return [
          {
            key: `${parent.slug}-root`,
            title: parent.name,
            subTitle: '',
          },
        ]
      }

      return children.map((child) => ({
        key: `${parent.slug}-${child.slug}`,
        title: child.name,
        subTitle: parent.name,
      }))
    })
  }, [categoryItems])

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
        <section className="hm010-hero" aria-label="Hero banner">
          <button type="button" className="hm010-nav-btn" aria-label="Previous slide">&lt;</button>
          <div className="hm010-hero-content">
            <p>A sofa designed for your everyday comfort.</p>
          </div>
          <button type="button" className="hm010-nav-btn" aria-label="Next slide">&gt;</button>
        </section>

        <div className="hm010-dots" aria-hidden="true">
          <span />
          <span />
          <span />
          <span />
          <span />
          <span />
        </div>

        <section className="hm010-section">
          <h2>Category</h2>
          <div className="hm010-category-grid">
            {categories.map((category) => (
              <article key={category.key} className="hm010-category-card">
                <div className="hm010-category-icon" aria-hidden="true" />
                <p>{category.title}</p>
                {category.subTitle && <small>{category.subTitle}</small>}
              </article>
            ))}
          </div>
        </section>

        <section className="hm010-section">
          <div className="hm010-section-header">
            <h2>Products recommended for you</h2>
            <div className="hm010-reel-controls">
              <button type="button" aria-label="Previous products">&lt;</button>
              <button type="button" aria-label="Next products">&gt;</button>
            </div>
          </div>
          <div className="hm010-recommended-row">
            {recommendedProducts.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        </section>

        <section className="hm010-section">
          <div className="hm010-section-header">
            <h2>Featured Articles</h2>
            <button type="button" className="hm010-view-all">View All</button>
          </div>
          <div className="hm010-article-row">
            {articles.map((article) => (
              <article key={article} className="hm010-article-card">
                <p>{article}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="hm010-section">
          <div className="hm010-tabs" role="tablist" aria-label="Product groups">
            <button type="button" role="tab" aria-selected="true">Furniture</button>
            <button type="button" role="tab" aria-selected="false">Bedding and Soft Furnishings</button>
            <button type="button" role="tab" aria-selected="false">Kitchen and Dining</button>
            <button type="button" role="tab" aria-selected="false">Storage</button>
          </div>
          <div className="hm010-product-grid">
            {tabProducts.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
          <div className="hm010-center">
            <button type="button" className="hm010-view-more">View More</button>
          </div>
        </section>
      </main>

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
