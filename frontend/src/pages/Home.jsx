import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import './Home.css'
import {
  getCarouselImages,
  getLandingBanners,
  getCategories,
  getCurrentUserId,
  getHomeAnnouncements,
  completeBudgetGame,
  getPersonalizedRecommendations,
  getProductRecommendations,
  getProductDetail,
  getProducts,
  getRecentlyViewed,
  getSessionId,
  startBudgetGame,
  submitBudgetGameRound,
  searchProducts,
} from '../services/api'
import {
  fallbackCategories,
  inlineCategoryFallback,
  getCategoryThumb,
  fetchCategoryImageSignedUrls,
  ProductCard,
  ProductDetailDrawer,
} from '../utils/productHelpers'

const carouselMeta = [
  {
    fileName: 'Designer_1.png',
    title: 'Design your perfect living room.',
  },
  {
    fileName: 'Designer_2.png',
    title: 'Make every corner feel premium.',
  },
  {
    fileName: 'Designer_3.png',
    title: 'Refresh your home with bold style.',
  },
  {
    fileName: '3d-rendering-for-interior-design-modern-1536x1536.webp',
    title: 'Discover modern interior inspiration.',
  },
  {
    fileName: '3d-rendering-for-interior-design-luxury-1536x1536.webp',
    title: 'Create a cozy luxury atmosphere.',
  },
]

const carouselBaseUrl = (
  import.meta.env.VITE_CAROUSEL_BASE_URL ||
  'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/carousel%20images'
).replace(/\/+$/, '')

const fallbackHeroSlides = carouselMeta.map((entry) => ({
  title: entry.title,
  imageUrl: `${carouselBaseUrl}/${encodeURIComponent(entry.fileName)}`,
  fileName: entry.fileName,
}))

const aiPromptBySlide = {
  'Designer_1.png': 'curate a modern living room collection with soft textures and practical comfort',
  'Designer_2.png': 'curate a premium minimalist interior collection with elevated finishes',
  'Designer_3.png': 'curate a bold contemporary collection with expressive color accents',
  '3d-rendering-for-interior-design-modern-1536x1536.webp': 'curate a sleek modern interior collection for urban homes',
  '3d-rendering-for-interior-design-luxury-1536x1536.webp': 'curate a cozy luxury interior collection with warm layered decor',
}

// Promotional landing banners shown between Category and Featured Items.
const landingBannerBaseUrl = (
  import.meta.env.VITE_BANNER_BASE_URL ||
  'https://storage.googleapis.com/cs-pcs-gcp-cr-10055-ecommerce-poc-assets/Banners-Landing%20page'
).replace(/\/+$/, '')

const landingBannerFiles = [
  'Home Page 1.png',
  'Home page 2.png',
  'Home page 3.png',
  'Home page 4.png',
  'Home page 5.png',
  'Home page 6.png',
  'Home page 7.png',
  'Home Page 8.png',
  'Home Page 9.png',
  'Home Page 10.png',
  'Home Page 11.png',
  'Home Page 12.png',
]

const fallbackLandingBanners = landingBannerFiles.map((fileName, index) => ({
  fileName,
  imageUrl: `${landingBannerBaseUrl}/${encodeURIComponent(fileName)}`,
  alt: `Promotion banner ${index + 1}`,
}))

const hasValidAuthToken = (token) => {
  if (!token) return false
  const normalized = String(token).trim().toLowerCase()
  return normalized !== 'null' && normalized !== 'undefined'
}

export default function Home({ onAddToCart }) {
  const navigate = useNavigate()
  const location = useLocation()
  // Don't use search params on home page anymore - search goes to /search page

  const [categoryItems, setCategoryItems] = useState([])
  const [allProducts, setAllProducts] = useState([])
  const [recommendedProducts, setRecommendedProducts] = useState([])
  const [recommendedLoading, setRecommendedLoading] = useState(true)
  const [recommendationSource, setRecommendationSource] = useState('')
  const [recentlyViewedProducts, setRecentlyViewedProducts] = useState([])
  const [recentlyViewedLoading, setRecentlyViewedLoading] = useState(true)
  const [homeProductsLoading, setHomeProductsLoading] = useState(true)
  const [currentSlide, setCurrentSlide] = useState(1)
  const [featuredOffset, setFeaturedOffset] = useState(0)
  const [recommendedOffset, setRecommendedOffset] = useState(0)
  const [recentlyViewedOffset, setRecentlyViewedOffset] = useState(0)
  const [selectedProduct, setSelectedProduct] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [reelSize, setReelSize] = useState(5) // Responsive carousel size
  const carouselRef = useRef(null)
  const mountedRef = useRef(true)
  const [carouselTranslate, setCarouselTranslate] = useState(0)
  const [heroSlides, setHeroSlides] = useState(fallbackHeroSlides)
  const [landingBanners, setLandingBanners] = useState(fallbackLandingBanners)
  const [remoteAnnouncements, setRemoteAnnouncements] = useState([])
  const [budgetGameState, setBudgetGameState] = useState(null)
  const [budgetGameLoading, setBudgetGameLoading] = useState(false)
  const [budgetGameSubmitting, setBudgetGameSubmitting] = useState(false)
  const [budgetGameResult, setBudgetGameResult] = useState(null)
  const [guestPromoBannerDismissed, setGuestPromoBannerDismissed] = useState(() => {
    if (typeof localStorage === 'undefined') return false
    const lastDismissed = localStorage.getItem('guest-promo-dismissed-at')
    if (!lastDismissed) return false
    const dismissedTime = Number(lastDismissed)
    const hoursSinceDismissal = (Date.now() - dismissedTime) / (1000 * 60 * 60)
    return hoursSinceDismissal < 24
  })
  const [isLoggedIn, setIsLoggedIn] = useState(() => {
    const token = localStorage.getItem('access_token')
    return hasValidAuthToken(token)
  })
  const isFirstSlide = currentSlide === 0
  const isLastSlide = currentSlide === heroSlides.length - 1

  // Compute pixel offset for the peek carousel — translateX(%) is relative to
  // the element itself, not the parent, so we must use pixel values.
  useEffect(() => {
    const compute = () => {
      if (!carouselRef.current) return
      const carouselWidth = carouselRef.current.clientWidth
      const firstSlide = carouselRef.current.querySelector('.hm010-hero-slide')
      if (!firstSlide) return

      const slideWidth = firstSlide.getBoundingClientRect().width
      const trackStyles = window.getComputedStyle(carouselRef.current.querySelector('.hm010-carousel-track'))
      const gap = Number.parseFloat(trackStyles.columnGap || trackStyles.gap) || 0
      const centeredOffset = (carouselWidth - slideWidth) / 2
      setCarouselTranslate(centeredOffset - currentSlide * (slideWidth + gap))
    }
    compute()
    window.addEventListener('resize', compute)
    return () => window.removeEventListener('resize', compute)
  }, [currentSlide])

  // Calculate responsive reel size based on screen width
  useEffect(() => {
    const calculateReelSize = () => {
      const width = window.innerWidth
      if (width < 640) return 2      // Mobile: 2 items
      if (width < 1024) return 3     // Tablet: 3 items
      if (width < 1440) return 4     // Small desktop: 4 items
      return 6                       // Large desktop: 6 items
    }
    
    setReelSize(calculateReelSize())
    window.addEventListener('resize', () => setReelSize(calculateReelSize()))
    return () => window.removeEventListener('resize', () => setReelSize(calculateReelSize()))
  }, [])

  // Sync auth state from storage
  useEffect(() => {
    const syncAuth = () => {
      const token = localStorage.getItem('access_token')
      setIsLoggedIn(hasValidAuthToken(token))
    }

    syncAuth()
    window.addEventListener('storage', syncAuth)
    window.addEventListener('focus', syncAuth)

    return () => {
      window.removeEventListener('storage', syncAuth)
      window.removeEventListener('focus', syncAuth)
    }
  }, [])

  const handleDismissGuestPromo = () => {
    localStorage.setItem('guest-promo-dismissed-at', String(Date.now()))
    setGuestPromoBannerDismissed(true)
  }

  // Load categories
  useEffect(() => {
    let isMounted = true
    const loadCategories = async () => {
      try {
        const res = await getCategories()
        if (isMounted) {
          const items = res.data?.items || []
          setCategoryItems(items)
          
          // Fetch signed URLs for all category images and trigger re-render
          const curatedFilenames = [
            'care-clean.png', 'dream-space.png', 'lounge-living.png', 'sit-relax.png', 'work-dine.png',
            'bright-living.png', 'style-decor.png', 'cook-serve.png', 'smart-kitchens.png',
            'festive-picks.png', 'garden-patio.png', 'pet-essentials.png', 'cozy-fabrics.png',
            'light-control.png', 'organize-lite.png'
          ]
          await fetchCategoryImageSignedUrls(curatedFilenames)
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

  // Load signed carousel image URLs from product-service
  useEffect(() => {
    let isMounted = true
    getCarouselImages()
      .then((res) => {
        if (!isMounted) return
        const items = res.data?.items || []
        if (!items.length) return

        const imageByFileName = new Map(items.map((item) => [item.file_name, item.image_url]))
        const nextSlides = carouselMeta.map((entry) => ({
          title: entry.title,
          fileName: entry.fileName,
          imageUrl: imageByFileName.get(entry.fileName) || `${carouselBaseUrl}/${encodeURIComponent(entry.fileName)}`,
        }))

        setHeroSlides(nextSlides)
      })
      .catch(() => {
        // Keep fallback URLs when API is unavailable.
      })
    return () => {
      isMounted = false
    }
  }, [])

  // Load signed landing banner URLs from product-service.
  useEffect(() => {
    let isMounted = true
    getLandingBanners()
      .then((res) => {
        if (!isMounted) return
        const items = Array.isArray(res.data?.items) ? res.data.items : []
        if (!items.length) return
        const mapped = items
          .filter((item) => item?.file_name && item?.image_url)
          .map((item, index) => ({
            fileName: item.file_name,
            imageUrl: item.image_url,
            alt: `Promotion banner ${index + 1}`,
          }))
        if (mapped.length) setLandingBanners(mapped)
      })
      .catch(() => {
        // Keep static URL fallback list when API is unavailable.
      })
    return () => {
      isMounted = false
    }
  }, [])

  // Load featured + recommended products
  useEffect(() => {
    let isMounted = true
    setHomeProductsLoading(true)

    const loadHomeProducts = async () => {
      try {
        // Keep the primary call lightweight to reduce gateway timeout risk.
        const res = await getProducts({ limit: 24, offset: 0 })
        const items = res.data?.items || []
        if (isMounted) setAllProducts(items)
        if (items.length) return
      } catch {
        // Fall through to search-based fallback.
      }

      try {
        // Fallback to search listing when /products intermittently times out.
        const fallbackRes = await searchProducts({ limit: 24, offset: 0, sortBy: 'relevance' })
        if (isMounted) setAllProducts(fallbackRes.data?.items || [])
      } catch {
        if (isMounted) setAllProducts([])
      } finally {
        if (isMounted) setHomeProductsLoading(false)
      }
    }

    loadHomeProducts()
    
    return () => { isMounted = false }
  }, [])

  useEffect(() => {
    const userId = getCurrentUserId()
    const sessionId = getSessionId()
    let alive = true

    getHomeAnnouncements({ userId, sessionId, limit: 3, includeImages: true })
      .then((res) => {
        if (!alive) return
        const items = Array.isArray(res.data?.announcements) ? res.data.announcements : []
        setRemoteAnnouncements(items)
      })
      .catch(() => {
        if (alive) setRemoteAnnouncements([])
      })

    return () => {
      alive = false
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

  const filteredProducts = useMemo(() => {
    // Home page always shows all products (no search filtering)
    return allProducts
  }, [allProducts])

  const featuredProducts = filteredProducts.filter((p) => p.is_featured)
  const nonFeaturedFallback = filteredProducts.filter((p) => !p.is_featured)
  const fallbackRecommendedProducts = nonFeaturedFallback.length > 0 ? nonFeaturedFallback : filteredProducts
  const recommendedPool = recommendedProducts.length > 0 ? recommendedProducts : fallbackRecommendedProducts
  const recentlyViewedPool = recentlyViewedProducts

  // Today's Deals — surface products that offer real value first:
  //   1. Actually discounted (compare_at_price > price)
  //   2. Highly rated & featured (editor's picks)
  //   3. Fallback to any featured product so the section is never empty.
  const dealsProducts = useMemo(() => {
    const withDiscount = filteredProducts
      .filter((p) => {
        const cap = Number(p.compare_at_price || 0)
        const price = Number(p.price || 0)
        return cap > 0 && price > 0 && cap > price
      })
      .map((p) => {
        const cap = Number(p.compare_at_price)
        const price = Number(p.price)
        const pct = Math.round(((cap - price) / cap) * 100)
        return { ...p, deal_kind: 'discount', discount_pct: pct }
      })
      .sort((a, b) => (b.discount_pct || 0) - (a.discount_pct || 0))

    if (withDiscount.length >= 4) return withDiscount

    const editorsPicks = filteredProducts
      .filter((p) => p.is_featured && !withDiscount.some((d) => d.id === p.id))
      .sort((a, b) => Number(b.rating_avg || 0) - Number(a.rating_avg || 0))
      .map((p) => ({ ...p, deal_kind: 'editors_pick' }))

    return [...withDiscount, ...editorsPicks]
  }, [filteredProducts])
  const announcementCards = useMemo(() => {
    if (remoteAnnouncements.length) {
      return remoteAnnouncements.map((item, idx) => ({
        id: item.id || `remote-card-${idx + 1}`,
        tone: item.banner_slot || 'teal',
        title: item.title,
        body: item.body,
        query: item.search_query || 'home decor',
        imageUrl: item.banner_image_url || null,
      }))
    }

    const leadRecommended = recommendedPool[0] || featuredProducts[0] || allProducts[0]
    const leadCategory = categories[0]
    const secondaryCategory = categories[1] || leadCategory
    const featuredCount = featuredProducts.length

    const moneyText = leadRecommended?.price
      ? `from ${Number(leadRecommended.price).toLocaleString('en-US')} ${leadRecommended.currency || 'JPY'}`
      : 'fresh picks this week'

    return [
      {
        id: 'local-shipping',
        tone: 'teal',
        title: 'Locally Shipped Trendy Items',
        body: leadCategory
          ? `AI found top ${leadCategory.title} looks ${moneyText}.`
          : `AI found top home looks ${moneyText}.`,
        query: leadCategory?.title || leadRecommended?.title || 'trending home',
        imageUrl: leadRecommended?.primary_image_url || leadRecommended?.image_url || null,
      },
      {
        id: 'coupon-window',
        tone: 'coral',
        title: 'Free Shipping Coupon',
        body: secondaryCategory
          ? `Bundle from ${secondaryCategory.title} to unlock delivery offers.`
          : 'Bundle 2 or more pieces to unlock delivery offers.',
        query: secondaryCategory?.title || recommendedPool[1]?.title || 'home essentials',
        imageUrl: recommendedPool[1]?.primary_image_url || recommendedPool[1]?.image_url || null,
      },
      {
        id: 'seasonal-offer',
        tone: 'sand',
        title: 'Up To 80% Off',
        body: featuredCount
          ? `${featuredCount} featured items boosted by AI relevance signals.`
          : 'Explore AI-ranked picks tuned to your browsing mood.',
        query: featuredProducts[0]?.title || leadCategory?.title || 'home decor',
        imageUrl: featuredProducts[0]?.primary_image_url || featuredProducts[0]?.image_url || null,
      },
    ]
  }, [allProducts, categories, featuredProducts, recommendedPool, remoteAnnouncements])

  // reelSize is now dynamically calculated based on screen width
  const featuredVisible = dealsProducts.slice(featuredOffset, featuredOffset + reelSize)
  const recommendedVisible = recommendedPool.slice(recommendedOffset, recommendedOffset + reelSize)
  const recentlyViewedVisible = recentlyViewedPool.slice(recentlyViewedOffset, recentlyViewedOffset + reelSize)

  // Reset reel offsets
  useEffect(() => {
    setFeaturedOffset(0)
  }, [allProducts.length])

  // Scroll to a section when navigated with a hash (e.g. header "Today's Deals"
  // link fires navigate('/#todays-deals')). We wait until dealsProducts have
  // loaded so the section has real height before scrolling.
  useEffect(() => {
    if (!location.hash) return
    const targetId = location.hash.replace('#', '')
    if (!targetId) return
    // Delay so images/products can layout first.
    const timer = window.setTimeout(() => {
      const el = document.getElementById(targetId)
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }
    }, 250)
    return () => window.clearTimeout(timer)
  }, [location.hash, location.key, dealsProducts.length])

  // Reset recommendation reel offset when recommendation data changes
  useEffect(() => {
    setRecommendedOffset(0)
  }, [recommendedProducts.length])

  useEffect(() => {
    setRecentlyViewedOffset(0)
  }, [recentlyViewedProducts.length])

  const loadRecommendations = useCallback(() => {
    const userId = getCurrentUserId()
    const sessionId = getSessionId()

    setRecommendedLoading(true)
    getPersonalizedRecommendations({ userId, sessionId, limit: 24 })
      .then(async (res) => {
        if (!mountedRef.current) return
        let items = res.data?.recommendations || []
        let source = res.data?.source || ''

        // Fallback: if personalized graph is sparse, seed recommendations from most recently viewed product.
        if (!items.length) {
          try {
            const recentRes = await getRecentlyViewed({ userId, sessionId, limit: 5 })
            const recentItems = recentRes.data?.items || []
            const seedProductId = recentItems[0]?.product_id
            if (seedProductId) {
              const productRecoRes = await getProductRecommendations(seedProductId, 24)
              items = productRecoRes.data?.recommendations || []
              source = productRecoRes.data?.source || source
            }
          } catch {
            // Keep personalized result as-is when fallback call fails.
          }
        }

        const normalized = items.map((item) => ({
          id: item.product_id,
          title: item.title,
          price: item.price,
          currency: item.currency,
          brand: item.brand || null,
          primary_image_url: item.image_url || null,
          reason: item.reason || null,
          reason_text: item.reason_text || null,
          signals: item.signals || null,
        }))

        setRecommendedProducts(normalized)
        setRecommendationSource(source)
      })
      .catch(() => {
        if (!mountedRef.current) return
        // Timeout fallback: derive recommendations from recently viewed seeds.
        const userId = getCurrentUserId()
        const sessionId = getSessionId()
        getRecentlyViewed({ userId, sessionId, limit: 5 })
          .then(async (recentRes) => {
            if (!mountedRef.current) return
            const seedProductId = (recentRes.data?.items || [])[0]?.product_id
            if (!seedProductId) {
              setRecommendedProducts([])
              setRecommendationSource('')
              return
            }

            const productRecoRes = await getProductRecommendations(seedProductId, 24)
            const items = productRecoRes.data?.recommendations || []
            const normalized = items.map((item) => ({
              id: item.product_id,
              title: item.title,
              price: item.price,
              currency: item.currency,
              brand: item.brand || null,
              primary_image_url: item.image_url || null,
              reason: item.reason || null,
              reason_text: item.reason_text || null,
              signals: item.signals || null,
            }))

            setRecommendedProducts(normalized)
            setRecommendationSource(productRecoRes.data?.source || '')
          })
          .catch(() => {
            if (mountedRef.current) {
              setRecommendedProducts([])
              setRecommendationSource('')
            }
          })
      })
      .finally(() => {
        if (mountedRef.current) setRecommendedLoading(false)
      })
  }, [])

  const loadRecentlyViewed = useCallback(() => {
    const userId = getCurrentUserId()
    const sessionId = getSessionId()

    setRecentlyViewedLoading(true)
    getRecentlyViewed({ userId, sessionId, limit: 24 })
      .then((res) => {
        if (!mountedRef.current) return
        const items = res.data?.items || []
        const normalized = items.map((item) => ({
          id: item.product_id,
          title: item.title,
          price: item.price,
          currency: item.currency,
          brand: item.brand || null,
          primary_image_url: item.image_url || null,
        }))
        setRecentlyViewedProducts(normalized)
      })
      .catch(() => {
        if (mountedRef.current) {
          setRecentlyViewedProducts([])
        }
      })
      .finally(() => {
        if (mountedRef.current) setRecentlyViewedLoading(false)
      })
  }, [])

  // Load personalized recommendations for current identity/session.
  useEffect(() => {
    loadRecommendations()
    loadRecentlyViewed()

    return () => {
      mountedRef.current = false
    }
  }, [loadRecommendations, loadRecentlyViewed])

  // Refresh recommendation strip when any ProductCard logs a click.
  useEffect(() => {
    const refresh = () => {
      loadRecommendations()
      loadRecentlyViewed()
    }
    window.addEventListener('recommendation-click-logged', refresh)
    return () => window.removeEventListener('recommendation-click-logged', refresh)
  }, [loadRecommendations, loadRecentlyViewed])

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

  const handleCategoryClick = (category) => {
    navigate(`/category/${category.slug}`, { state: { categoryTitle: category.title } })
  }

  const handleHeroCollectionOpen = (slide) => {
    const prompt = aiPromptBySlide[slide.fileName] || `curate an AI collection inspired by ${slide.title}`
    const params = new URLSearchParams({
      prompt,
      heroTitle: slide.title,
      heroImageUrl: slide.imageUrl,
      seed: `${Date.now()}`,
    })
    navigate(`/ai-collection?${params.toString()}`)
  }

  const handleStartBudgetChallenge = useCallback(() => {
    if (budgetGameLoading) return
    setBudgetGameLoading(true)
    setBudgetGameResult(null)

    const userId = getCurrentUserId()
    const sessionId = getSessionId()
    const preferredRoom = categories[0]?.title ? `${categories[0].title.toLowerCase()} room` : 'living-room'

    startBudgetGame({
      userId,
      sessionId,
      roomType: preferredRoom,
      targetBudget: 40000,
      rounds: 3,
      optionsPerRound: 3,
    })
      .then((res) => {
        const payload = res.data || {}
        setBudgetGameState({
          gameSessionId: payload.game_session_id,
          roomType: payload.room_type,
          targetBudget: payload.target_budget,
          currency: payload.currency || 'JPY',
          rounds: payload.rounds || [],
          roundsTotal: payload.rounds_total || 0,
          currentRound: 1,
          runningTotal: 0,
          remainingBudget: payload.target_budget || 0,
          selections: {},
        })
      })
      .catch(() => {
        setBudgetGameState(null)
      })
      .finally(() => {
        setBudgetGameLoading(false)
      })
  }, [budgetGameLoading, categories])

  const handleBudgetOptionSelect = useCallback((option) => {
    if (!budgetGameState || budgetGameSubmitting) return
    const roundNumber = budgetGameState.currentRound
    setBudgetGameSubmitting(true)

    submitBudgetGameRound({
      gameSessionId: budgetGameState.gameSessionId,
      roundNumber,
      selectedProductId: option.product_id,
    })
      .then(async (res) => {
        const payload = res.data || {}
        const nextSelections = {
          ...budgetGameState.selections,
          [String(roundNumber)]: option,
        }

        if (payload.is_complete) {
          const completeRes = await completeBudgetGame({ gameSessionId: budgetGameState.gameSessionId })
          setBudgetGameResult(completeRes.data || null)
        }

        setBudgetGameState((prev) => {
          if (!prev) return prev
          return {
            ...prev,
            selections: nextSelections,
            runningTotal: payload.running_total ?? prev.runningTotal,
            remainingBudget: payload.remaining_budget ?? prev.remainingBudget,
            currentRound: payload.is_complete ? prev.currentRound : Math.min(prev.currentRound + 1, prev.roundsTotal),
          }
        })
      })
      .catch(() => {})
      .finally(() => {
        setBudgetGameSubmitting(false)
      })
  }, [budgetGameState, budgetGameSubmitting])

  const activeBudgetRound = budgetGameState
    ? budgetGameState.rounds.find((round) => round.round_number === budgetGameState.currentRound)
    : null

  return (
    <>
      <main className="hm010-main">
        {/* HERO CAROUSEL — peek carousel showing adjacent slides on both sides */}
        <section className="hm010-section hm010-section--hero">
          {/* Overlaid AI concierge trigger — dispatches a global event that the
              AiConcierge widget listens for. Placed here (instead of a
              bottom-right FAB) so it never collides with the cart popup. */}
          <button
            type="button"
            className="hm010-hero-ai-pill"
            onClick={() => window.dispatchEvent(new CustomEvent('open-ai-concierge'))}
            aria-label="Open HomeDeco AI shopping assistant"
          >
            <span className="hm010-hero-ai-pill-star" aria-hidden="true">✦</span>
            <span className="hm010-hero-ai-pill-text">HomeDeco AI</span>
            <span className="hm010-hero-ai-pill-dot" aria-hidden="true" />
          </button>

          <div ref={carouselRef} className="hm010-carousel-outer" aria-label="Home hero carousel">
            <div
              className="hm010-carousel-track"
              style={{ transform: `translateX(${carouselTranslate}px)` }}
            >
              {heroSlides.map((text, index) => (
                <div
                  key={text.fileName}
                  className={`hm010-hero-slide hm010-hero-clickable${index === currentSlide ? ' is-active' : ''}`}
                  role="button"
                  tabIndex={0}
                  onClick={() => handleHeroCollectionOpen(text)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      handleHeroCollectionOpen(text)
                    }
                  }}
                >
                  <img
                    className="hm010-hero-media"
                    src={text.imageUrl}
                    alt={text.title}
                    loading="lazy"
                  />
                  <div className="hm010-hero-overlay" />
                  <p>{text.title}</p>
                  <span className="hm010-hero-cta">Open AI Collection</span>
                </div>
              ))}
            </div>

            {!isFirstSlide && (
              <button
                type="button"
                className="hm010-nav-btn hm010-carousel-prev"
                onClick={() => setCurrentSlide((p) => Math.max(p - 1, 0))}
                aria-label="Previous slide"
              >
                &#8249;
              </button>
            )}
            {!isLastSlide && (
              <button
                type="button"
                className="hm010-nav-btn hm010-carousel-next"
                onClick={() => setCurrentSlide((p) => Math.min(p + 1, heroSlides.length - 1))}
                aria-label="Next slide"
              >
                &#8250;
              </button>
            )}
          </div>

          <div className="hm010-dots" aria-label="Carousel indicators">
            {heroSlides.map((text, index) => (
              <span
                key={text.fileName}
                role="button"
                tabIndex={0}
                aria-label={`Go to slide ${index + 1}`}
                className={index === currentSlide ? 'is-active' : ''}
                onClick={() => setCurrentSlide(index)}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setCurrentSlide(index) }}
              />
            ))}
          </div>
        </section>

        <section className="hm010-section hm010-section--ai-picks">
          <div className="hm010-ai-headline">
            <h2>AI Collection Picks</h2>
            <p>Tap a mood to open a dynamic AI-curated collection with explainable recommendations.</p>
          </div>
          <div className="hm010-ai-pick-grid">
            {heroSlides.map((slide) => (
              <article
                key={`ai-${slide.fileName}`}
                className="hm010-ai-pick-card"
                role="button"
                tabIndex={0}
                onClick={() => handleHeroCollectionOpen(slide)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    handleHeroCollectionOpen(slide)
                  }
                }}
              >
                <img src={slide.imageUrl} alt={slide.title} loading="lazy" />
                <div>
                  <p>{slide.title}</p>
                  <span>AI Curated • Clickable Journey</span>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="hm010-section hm010-section--announcements" aria-label="AI generated announcements">
          <div className="hm010-announcement-headline">
            <h2>Today at HomeDeco</h2>
            <p>AI-generated announcements based on live catalog and recommendation data.</p>
          </div>
          <div className="hm010-announcement-grid">
            {announcementCards.map((card) => (
              <button
                key={card.id}
                type="button"
                className={`hm010-announcement-card hm010-announcement-card--${card.tone}`}
                onClick={() => navigate(`/search?q=${encodeURIComponent(card.query)}`)}
                aria-label={`${card.title}: ${card.body}`}
                style={card.imageUrl ? {
                  backgroundImage: `linear-gradient(125deg, rgba(14, 23, 40, 0.72), rgba(14, 23, 40, 0.26)), url(${card.imageUrl})`,
                  backgroundSize: 'cover',
                  backgroundPosition: 'center',
                } : undefined}
              >
                <strong>{card.title}</strong>
                <span>{card.body}</span>
              </button>
            ))}
          </div>
        </section>

        <section className="hm010-section hm010-section--budget-game" aria-label="Affordable Luxury Challenge">
          <div className="hm010-budget-headline">
            <h2>Affordable Luxury Challenge</h2>
            <p>Pick one item each round and finish the setup under JPY 40,000 to unlock up to 20% offer.</p>
          </div>

          {!budgetGameState && (
            <div className="hm010-budget-start-wrap">
              <button type="button" className="hm010-budget-start-btn" onClick={handleStartBudgetChallenge} disabled={budgetGameLoading}>
                {budgetGameLoading ? 'Preparing challenge...' : 'Start Challenge'}
              </button>
            </div>
          )}

          {budgetGameState && !budgetGameResult && (
            <div className="hm010-budget-game-board">
              <div className="hm010-budget-game-meta">
                <span>Round {budgetGameState.currentRound} / {budgetGameState.roundsTotal}</span>
                <span>Spent: JPY {Number(budgetGameState.runningTotal || 0).toLocaleString('en-US')}</span>
                <span>Left: JPY {Number(Math.max(0, budgetGameState.remainingBudget || 0)).toLocaleString('en-US')}</span>
              </div>

              <div className="hm010-budget-option-grid">
                {(activeBudgetRound?.options || []).map((option) => (
                  <button
                    key={option.product_id}
                    type="button"
                    className="hm010-budget-option-card"
                    disabled={budgetGameSubmitting}
                    onClick={() => handleBudgetOptionSelect(option)}
                  >
                    <img src={option.image_url || inlineCategoryFallback} alt={option.title} loading="lazy" />
                    <strong>{option.title}</strong>
                    <span>JPY {Number(option.price || 0).toLocaleString('en-US')}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {budgetGameResult && (
            <div className="hm010-budget-result-card">
              <strong>Challenge Complete</strong>
              <p>
                Total: JPY {Number(budgetGameResult.final_total || 0).toLocaleString('en-US')} / Target: JPY {Number(budgetGameResult.target_budget || 0).toLocaleString('en-US')}
              </p>
              <p>Score: {budgetGameResult.score}</p>
              {budgetGameResult.reward?.coupon_code ? (
                <p className="hm010-budget-reward">Offer unlocked: {budgetGameResult.reward.coupon_code}</p>
              ) : (
                <p className="hm010-budget-reward">Play again tomorrow for the next offer challenge.</p>
              )}
              <button type="button" className="hm010-budget-start-btn" onClick={handleStartBudgetChallenge}>
                Play Again
              </button>
            </div>
          )}
        </section>

        {/* GUEST LOYALTY PROMOTION BANNER - Premium Ecommerce Design */}
        {!isLoggedIn && !guestPromoBannerDismissed && (
          <section className="hm010-section hm010-section--guest-promo">
            <div className="hm010-guest-promo-banner">
              <button
                type="button"
                className="hm010-guest-promo-dismiss"
                onClick={handleDismissGuestPromo}
                aria-label="Dismiss promotion"
              >
                ✕
              </button>
              <div className="hm010-guest-promo-badge">MEMBERS ONLY</div>
              <div className="hm010-guest-promo-main">
                <div className="hm010-guest-promo-left">
                  <div className="hm010-guest-promo-headline">
                    <span className="hm010-guest-promo-tagline">Unlock Exclusive Rewards</span>
                    <h2 className="hm010-guest-promo-title">
                      Get <span className="hm010-guest-promo-highlight">¥500 OFF</span> Your First Order
                    </h2>
                    <p className="hm010-guest-promo-subtitle">
                      Join HomeDeco Rewards — earn points, unlock coupons, and enjoy free shipping.
                    </p>
                  </div>
                  <div className="hm010-guest-promo-perks">
                    <div className="hm010-guest-promo-perk">
                      <span className="hm010-guest-promo-perk-icon">🎁</span>
                      <span>Earn Points</span>
                    </div>
                    <div className="hm010-guest-promo-perk">
                      <span className="hm010-guest-promo-perk-icon">🚚</span>
                      <span>Free Shipping</span>
                    </div>
                    <div className="hm010-guest-promo-perk">
                      <span className="hm010-guest-promo-perk-icon">🎡</span>
                      <span>Spin & Win</span>
                    </div>
                    <div className="hm010-guest-promo-perk">
                      <span className="hm010-guest-promo-perk-icon">⭐</span>
                      <span>Member Deals</span>
                    </div>
                  </div>
                </div>
                <div className="hm010-guest-promo-right">
                  <button
                    type="button"
                    className="hm010-guest-promo-cta"
                    onClick={() => navigate('/register')}
                  >
                    <span>Join Free — It Takes 30 Seconds</span>
                    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M5 12h14M12 5l7 7-7 7" />
                    </svg>
                  </button>
                  <button
                    type="button"
                    className="hm010-guest-promo-signin"
                    onClick={() => navigate('/login')}
                  >
                    Already a member? <strong>Sign In</strong>
                  </button>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* CATEGORIES — clicking navigates to /category/:slug */}
        <section className="hm010-section hm010-section--categories">
          <h2>Category</h2>
          <div className="hm010-category-grid">
            {categories.map((category) => (
              <article
                key={category.key}
                className="hm010-category-card hm010-category-clickable"
                role="button"
                tabIndex={0}
                onClick={() => handleCategoryClick(category)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    handleCategoryClick(category)
                  }
                }}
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

        {/* TODAY'S DEALS & EDITOR'S PICKS */}
        <section id="todays-deals" className="hm010-section hm010-section--product-reel">
          <div className="hm010-section-header">
            <div className="hm010-reco-headline">
              <h2>Today's Deals</h2>
              <span className="hm010-reco-source">Hand-picked value · limited time</span>
            </div>
            {dealsProducts.length > reelSize && (
              <div className="hm010-reel-controls">
                <button
                  className="hm010-reel-arrow-btn"
                  type="button"
                  aria-label="Previous deals"
                  disabled={featuredOffset === 0}
                  onClick={() => setFeaturedOffset((p) => Math.max(0, p - reelSize))}
                >
                  <span aria-hidden="true">&#x2039;</span>
                </button>
                <button
                  className="hm010-reel-arrow-btn"
                  type="button"
                  aria-label="Next deals"
                  disabled={featuredOffset + reelSize >= dealsProducts.length}
                  onClick={() => setFeaturedOffset((p) => p + reelSize)}
                >
                  <span aria-hidden="true">&#x203A;</span>
                </button>
              </div>
            )}
          </div>
          {featuredVisible.length > 0 ? (
            <div className="hm010-recommended-row">
              {featuredVisible.map((p) => (
                <ProductCard key={p.id} product={p} onSelect={handleSelectProduct} onAddToCart={onAddToCart} trackingContext="home-deals" />
              ))}
            </div>
          ) : homeProductsLoading ? (
            <p className="hm010-loading">Loading today's deals...</p>
          ) : (
            <p className="hm010-loading">No deals right now — check back soon!</p>
          )}
        </section>

        {/* RECOMMENDED */}
        <section className="hm010-section hm010-section--product-reel">
          <div className="hm010-section-header">
            <div className="hm010-reco-headline">
              <h2>Products recommended for you</h2>
              {recommendationSource && <span className="hm010-reco-source">{recommendationSource.replaceAll('-', ' ')}</span>}
            </div>
            {recommendedPool.length > reelSize && (
              <div className="hm010-reel-controls">
                <button
                  className="hm010-reel-arrow-btn"
                  type="button"
                  aria-label="Previous recommendations"
                  disabled={recommendedOffset === 0}
                  onClick={() => setRecommendedOffset((p) => Math.max(0, p - reelSize))}
                >
                  <span aria-hidden="true">&#x2039;</span>
                </button>
                <button
                  className="hm010-reel-arrow-btn"
                  type="button"
                  aria-label="Next recommendations"
                  disabled={recommendedOffset + reelSize >= recommendedPool.length}
                  onClick={() => setRecommendedOffset((p) => p + reelSize)}
                >
                  <span aria-hidden="true">&#x203A;</span>
                </button>
              </div>
            )}
          </div>
          {recommendedVisible.length > 0 ? (
            <div className="hm010-recommended-row">
              {recommendedVisible.map((p) => (
                <ProductCard key={p.id} product={p} onSelect={handleSelectProduct} onAddToCart={onAddToCart} trackingContext="home-recommended" />
              ))}
            </div>
          ) : recommendedLoading ? (
            <p className="hm010-loading">Loading recommended products...</p>
          ) : (
            <p className="hm010-loading">No recommended products right now.</p>
          )}
        </section>

{/* RECENTLY VIEWED */}
<section className="hm010-section hm010-section--product-reel">
  <div className="hm010-section-header">
    <h2>Recently viewed</h2>

    {recentlyViewedPool.length > reelSize && (
      <div className="hm010-reel-controls">
        <button
          className="hm010-reel-arrow-btn"
          type="button"
          aria-label="Previous recently viewed products"
          disabled={recentlyViewedOffset === 0}
          onClick={() =>
            setRecentlyViewedOffset((p) => Math.max(0, p - reelSize))
          }
        >
          <span aria-hidden="true">&#x2039;</span>
        </button>

        <button
          className="hm010-reel-arrow-btn"
          type="button"
          aria-label="Next recently viewed products"
          disabled={
            recentlyViewedOffset + reelSize >= recentlyViewedPool.length
          }
          onClick={() =>
            setRecentlyViewedOffset((p) => p + reelSize)
          }
        >
          <span aria-hidden="true">&#x203A;</span>
        </button>
      </div>
    )}
  </div>

  {recentlyViewedVisible.length > 0 ? (
    <div className="hm010-recommended-row">
      {recentlyViewedVisible.map((p) => (
        <ProductCard
          key={p.id}
          product={p}
          onSelect={handleSelectProduct}
          onAddToCart={onAddToCart}
          trackingContext="home-recently-viewed"
        />
      ))}
    </div>
  ) : recentlyViewedLoading ? (
    <p className="hm010-loading">
      Loading recently viewed products...
    </p>
  ) : (
    <p className="hm010-loading">
      No recently viewed products yet.
    </p>
  )}
</section>

{/* PROMO BANNERS — stacked one by one below recommendations */}
<section
  className="hm010-section hm010-section--banners"
  aria-label="Promotions"
>
  <div className="hm010-banner-list">
    {landingBanners.map((banner) => (
      <div
        key={banner.fileName}
        className="hm010-banner-stage"
      >
        <img
          src={banner.imageUrl}
          alt={banner.alt}
          className="hm010-banner-image"
          loading="lazy"
          onError={(e) => {
            e.currentTarget.style.display = 'none'
            // Hide the banner stage if image fails to load
            if (e.currentTarget.parentElement) {
              e.currentTarget.parentElement.style.display = 'none'
            }
          }}
        />
      </div>
    ))}
  </div>
</section>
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

