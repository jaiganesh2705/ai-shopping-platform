-- ============================================================================
-- AI SEMANTIC SEARCH TABLES - Safe Creation (Handles Existing Objects)
-- Run these queries directly on Cloud SQL database
-- ============================================================================

-- Step 1: Drop existing indexes (in case of previous partial run)
DROP INDEX IF EXISTS idx_pk_product_id CASCADE;
DROP INDEX IF EXISTS idx_pk_keyword CASCADE;
DROP INDEX IF EXISTS idx_pk_is_active CASCADE;
DROP INDEX IF EXISTS idx_inv_product_id CASCADE;
DROP INDEX IF EXISTS idx_inv_warehouse_id CASCADE;
DROP INDEX IF EXISTS idx_inv_stock_qty CASCADE;
DROP INDEX IF EXISTS idx_ush_user_id CASCADE;
DROP INDEX IF EXISTS idx_ush_query_text CASCADE;
DROP INDEX IF EXISTS idx_ush_created_at CASCADE;
DROP INDEX IF EXISTS idx_ush_session_id CASCADE;
DROP INDEX IF EXISTS idx_sq_query_text CASCADE;
DROP INDEX IF EXISTS idx_sq_created_at CASCADE;
DROP INDEX IF EXISTS idx_sq_is_trending CASCADE;
DROP INDEX IF EXISTS idx_urs_user_id CASCADE;
DROP INDEX IF EXISTS idx_urs_session_id CASCADE;
DROP INDEX IF EXISTS idx_urs_query_text CASCADE;
DROP INDEX IF EXISTS idx_urs_last_searched_at CASCADE;
DROP INDEX IF EXISTS idx_urc_user_id CASCADE;
DROP INDEX IF EXISTS idx_urc_session_id CASCADE;
DROP INDEX IF EXISTS idx_urc_product_id CASCADE;
DROP INDEX IF EXISTS idx_urc_last_clicked_at CASCADE;
DROP INDEX IF EXISTS idx_pc_product_a_id CASCADE;
DROP INDEX IF EXISTS idx_pc_product_b_id CASCADE;
DROP INDEX IF EXISTS idx_pc_last_updated_at CASCADE;

-- Step 2: Drop existing tables (if re-running)
DROP TABLE IF EXISTS search_queries CASCADE;
DROP TABLE IF EXISTS user_search_history CASCADE;
DROP TABLE IF EXISTS product_cooccurrence CASCADE;
DROP TABLE IF EXISTS user_recent_clicks CASCADE;
DROP TABLE IF EXISTS user_recent_searches CASCADE;
DROP TABLE IF EXISTS inventory CASCADE;
DROP TABLE IF EXISTS product_keywords CASCADE;

-- Optional diagnostics (run manually) to inspect base table keys:
-- SELECT conname, contype, conrelid::regclass AS table_name, pg_get_constraintdef(oid)
-- FROM pg_constraint
-- WHERE conrelid IN ('products'::regclass, 'users'::regclass)
-- ORDER BY table_name, contype;

-- ============================================================================
-- Table 1: Product Keywords
-- Stores curated keywords per product for better search relevance
-- ============================================================================
CREATE TABLE product_keywords (
    id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL,
    keyword VARCHAR(100) NOT NULL,
    priority INTEGER NOT NULL DEFAULT 100,
    source VARCHAR(50) NOT NULL DEFAULT 'manual',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Add unique constraint
ALTER TABLE product_keywords ADD CONSTRAINT uq_product_keyword UNIQUE (product_id, keyword);

-- Create indexes
CREATE INDEX idx_pk_product_id ON product_keywords(product_id);
CREATE INDEX idx_pk_keyword ON product_keywords(keyword);
CREATE INDEX idx_pk_is_active ON product_keywords(is_active);

-- ============================================================================
-- Table 2: Inventory
-- Warehouse-level stock management
-- ============================================================================
CREATE TABLE inventory (
    id SERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL,
    warehouse_id INTEGER NOT NULL,
    warehouse_name VARCHAR(150) NOT NULL,
    stock_qty INTEGER NOT NULL DEFAULT 0,
    reorder_level INTEGER NOT NULL DEFAULT 10,
    location VARCHAR(200),
    last_counted_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Add unique constraint
ALTER TABLE inventory ADD CONSTRAINT uq_product_warehouse UNIQUE (product_id, warehouse_id);

-- Create indexes
CREATE INDEX idx_inv_product_id ON inventory(product_id);
CREATE INDEX idx_inv_warehouse_id ON inventory(warehouse_id);
CREATE INDEX idx_inv_stock_qty ON inventory(stock_qty);

-- ============================================================================
-- Table 3: User Search History
-- Tracks every search for personalization and analytics
-- ============================================================================
CREATE TABLE user_search_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    query_text VARCHAR(500) NOT NULL,
    intent VARCHAR(50),
    result_count INTEGER NOT NULL DEFAULT 0,
    clicked_product_id INTEGER,
    dwell_time_ms INTEGER,
    session_id VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Create indexes
CREATE INDEX idx_ush_user_id ON user_search_history(user_id);
CREATE INDEX idx_ush_query_text ON user_search_history(query_text);
CREATE INDEX idx_ush_created_at ON user_search_history(created_at);
CREATE INDEX idx_ush_session_id ON user_search_history(session_id);

-- ============================================================================
-- Table 4: Search Queries
-- Aggregated search analytics and trending queries
-- ============================================================================
CREATE TABLE search_queries (
    id SERIAL PRIMARY KEY,
    query_text VARCHAR(500) NOT NULL,
    detected_intent VARCHAR(50),
    search_count INTEGER NOT NULL DEFAULT 1,
    result_count_avg DECIMAL(5, 1),
    click_through_rate DECIMAL(4, 2),
    conversion_rate DECIMAL(4, 2),
    top_clicked_product_id INTEGER,
    is_trending BOOLEAN NOT NULL DEFAULT FALSE,
    last_searched_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Add unique constraint
ALTER TABLE search_queries ADD CONSTRAINT uq_search_query_text UNIQUE (query_text);

-- Create indexes
CREATE INDEX idx_sq_query_text ON search_queries(query_text);
CREATE INDEX idx_sq_created_at ON search_queries(created_at);
CREATE INDEX idx_sq_is_trending ON search_queries(is_trending);

-- ============================================================================
-- Table 5: User Recent Searches
-- Collapsed recent searches per identity for quick personalization
-- ============================================================================
CREATE TABLE user_recent_searches (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    session_id VARCHAR(100),
    query_text VARCHAR(500) NOT NULL,
    intent VARCHAR(50),
    search_count INTEGER NOT NULL DEFAULT 1,
    last_result_count INTEGER NOT NULL DEFAULT 0,
    last_searched_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_urs_user_id ON user_recent_searches(user_id);
CREATE INDEX idx_urs_session_id ON user_recent_searches(session_id);
CREATE INDEX idx_urs_query_text ON user_recent_searches(query_text);
CREATE INDEX idx_urs_last_searched_at ON user_recent_searches(last_searched_at);

-- ============================================================================
-- Table 6: User Recent Clicks
-- Collapsed recent clicks per identity for recommendation seeding
-- ============================================================================
CREATE TABLE user_recent_clicks (
    id SERIAL PRIMARY KEY,
    user_id INTEGER,
    session_id VARCHAR(100),
    product_id INTEGER NOT NULL,
    click_count INTEGER NOT NULL DEFAULT 1,
    last_clicked_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_urc_user_id ON user_recent_clicks(user_id);
CREATE INDEX idx_urc_session_id ON user_recent_clicks(session_id);
CREATE INDEX idx_urc_product_id ON user_recent_clicks(product_id);
CREATE INDEX idx_urc_last_clicked_at ON user_recent_clicks(last_clicked_at);

-- ============================================================================
-- Table 7: Product Cooccurrence
-- Collaborative filtering signal for recommendations
-- ============================================================================
CREATE TABLE product_cooccurrence (
    id SERIAL PRIMARY KEY,
    product_a_id INTEGER NOT NULL,
    product_b_id INTEGER NOT NULL,
    cooccurrence_count INTEGER NOT NULL DEFAULT 1,
    score DECIMAL(8, 4) NOT NULL DEFAULT 0,
    last_updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_product_cooccurrence_order CHECK (product_a_id < product_b_id),
    CONSTRAINT uq_product_cooccurrence_pair UNIQUE (product_a_id, product_b_id)
);

CREATE INDEX idx_pc_product_a_id ON product_cooccurrence(product_a_id);
CREATE INDEX idx_pc_product_b_id ON product_cooccurrence(product_b_id);
CREATE INDEX idx_pc_last_updated_at ON product_cooccurrence(last_updated_at);

-- Optional hardening (run only if products.id and users.id are unique/primary keys):
-- ALTER TABLE product_keywords
--   ADD CONSTRAINT fk_product_keywords_product_id FOREIGN KEY (product_id)
--   REFERENCES products(id) ON DELETE CASCADE;
-- ALTER TABLE inventory
--   ADD CONSTRAINT fk_inventory_product_id FOREIGN KEY (product_id)
--   REFERENCES products(id) ON DELETE CASCADE;
-- ALTER TABLE user_search_history
--   ADD CONSTRAINT fk_user_search_history_user_id FOREIGN KEY (user_id)
--   REFERENCES users(id) ON DELETE CASCADE;
-- ALTER TABLE user_search_history
--   ADD CONSTRAINT fk_user_search_history_clicked_product_id FOREIGN KEY (clicked_product_id)
--   REFERENCES products(id) ON DELETE SET NULL;
-- ALTER TABLE search_queries
--   ADD CONSTRAINT fk_search_queries_top_clicked_product_id FOREIGN KEY (top_clicked_product_id)
--   REFERENCES products(id) ON DELETE SET NULL;

-- ============================================================================
-- Sample Data for Testing
-- ============================================================================

-- Sample product keywords for popular products
INSERT INTO product_keywords (product_id, keyword, priority, source) VALUES
(5516, 'storage', 150, 'ai'),
(5516, 'bags', 140, 'ai'),
(5516, 'moving', 130, 'ai'),
(5516, 'boxes', 140, 'extracted'),
(5516, 'organizing', 120, 'manual'),
(5516, 'packing', 130, 'ai'),
(5520, 'stool', 150, 'manual'),
(5520, 'chair', 140, 'manual'),
(5520, 'seating', 120, 'manual'),
(5520, 'black', 100, 'extracted'),
(5521, 'net', 140, 'manual'),
(5521, 'outdoor', 130, 'manual'),
(5521, 'patio', 120, 'manual')
ON CONFLICT (product_id, keyword) DO NOTHING;

-- Sample inventory for warehouses
INSERT INTO inventory (product_id, warehouse_id, warehouse_name, stock_qty, reorder_level, location) VALUES
(5516, 1, 'Tokyo Central', 144, 20, 'TYO-A-12-3'),
(5516, 2, 'Osaka South', 85, 20, 'OSA-B-05-1'),
(5520, 1, 'Tokyo Central', 120, 15, 'TYO-C-08-2'),
(5520, 2, 'Osaka South', 60, 15, 'OSA-C-04-1'),
(5521, 1, 'Tokyo Central', 45, 10, 'TYO-D-02-1'),
(5521, 2, 'Osaka South', 30, 10, 'OSA-D-01-2')
ON CONFLICT (product_id, warehouse_id) DO NOTHING;

-- ============================================================================
-- Verification Queries
-- ============================================================================

SELECT 'Tables created successfully!' as status;

-- Check if tables exist
SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' 
AND table_name IN (
    'product_keywords',
    'inventory',
    'user_search_history',
    'search_queries',
    'user_recent_searches',
    'user_recent_clicks',
    'product_cooccurrence'
)
ORDER BY table_name;

-- View sample data
SELECT 'Product Keywords:' as section; SELECT * FROM product_keywords LIMIT 5;
SELECT 'Inventory:' as section; SELECT * FROM inventory LIMIT 5;
SELECT 'Search Queries:' as section; SELECT * FROM search_queries;
SELECT 'Search History:' as section; SELECT * FROM user_search_history;
SELECT 'Recent Searches:' as section; SELECT * FROM user_recent_searches LIMIT 5;
SELECT 'Recent Clicks:' as section; SELECT * FROM user_recent_clicks LIMIT 5;
SELECT 'Product Cooccurrence:' as section; SELECT * FROM product_cooccurrence LIMIT 5;
