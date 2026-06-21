-- Category Seed Data
-- Maps screen display names (Column A/B) to backend slugs (Column C/D)
-- File: backend/product-service/scripts/seed_categories.sql

BEGIN;

-- =============================================================
-- MAIN CATEGORIES (Level 1 - Column A / Column C)
-- =============================================================
INSERT INTO categories (parent_id, name, slug, is_active, sort_order, created_at, updated_at)
VALUES
  (NULL, 'Furniture',           'furniture',                 true, 1, NOW(), NOW()),
  (NULL, 'Sleep & Comfort',     'bedding-soft-furnishings',  true, 2, NOW(), NOW()),
  (NULL, 'Kitchen & Dining',    'kitchen-dining',            true, 3, NOW(), NOW()),
  (NULL, 'Storage',             'storage-organization',       true, 4, NOW(), NOW()),
  (NULL, 'Home Decor',          'home-decor-interior-goods', true, 5, NOW(), NOW()),
  (NULL, 'Everyday Essentials', 'daily-essentials',          true, 6, NOW(), NOW()),
  (NULL, 'Lifestyle',           'specialty-lifestyle',       true, 7, NOW(), NOW())
ON CONFLICT (slug) DO UPDATE
  SET name = EXCLUDED.name,
      parent_id = EXCLUDED.parent_id,
      sort_order = EXCLUDED.sort_order,
      updated_at = NOW();


-- =============================================================
-- SUB CATEGORIES (Level 2 - Column B / Column D)
-- Parent references are resolved by parent slug (safe across environments)
-- =============================================================
INSERT INTO categories (parent_id, name, slug, is_active, sort_order, created_at, updated_at)
VALUES
  -- Furniture subs
  ((SELECT id FROM categories WHERE slug = 'furniture'), 'Sit & Relax',    'chairs',                    true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'furniture'), 'Lounge Living',  'sofas-armchairs',            true, 2, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'furniture'), 'Dream Space',    'beds-mattresses',            true, 3, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'furniture'), 'Work & Dine',    'tables-desks',               true, 4, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'furniture'), 'Fresh Spaces',   'bathroom-furniture-storage', true, 5, NOW(), NOW()),

  -- Sleep & Comfort subs
  ((SELECT id FROM categories WHERE slug = 'bedding-soft-furnishings'), 'Cozy Fabrics',  'textiles',        true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'bedding-soft-furnishings'), 'Light Control', 'curtains-blinds', true, 2, NOW(), NOW()),

  -- Kitchen & Dining subs
  ((SELECT id FROM categories WHERE slug = 'kitchen-dining'), 'Cook & Serve',   'kitchenware-tableware', true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'kitchen-dining'), 'Smart Kitchens', 'kitchens',              true, 2, NOW(), NOW()),

  -- Storage subs
  ((SELECT id FROM categories WHERE slug = 'storage-organization'), 'Organize Lite', 'small-storage-organisers', true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'storage-organization'), 'Declutter Hub', 'storage-organisation',     true, 2, NOW(), NOW()),

  -- Home Decor subs
  ((SELECT id FROM categories WHERE slug = 'home-decor-interior-goods'), 'Bright Living',  'lighting',         true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'home-decor-interior-goods'), 'Style & Decor',  'decoration',       true, 2, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'home-decor-interior-goods'), 'Improve & Build','home-improvement', true, 3, NOW(), NOW()),

  -- Everyday Essentials subs
  ((SELECT id FROM categories WHERE slug = 'daily-essentials'), 'Gourmet Corner', 'food-beverages',   true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'daily-essentials'), 'Care & Clean',   'laundry-cleaning', true, 2, NOW(), NOW()),

  -- Lifestyle subs
  ((SELECT id FROM categories WHERE slug = 'specialty-lifestyle'), 'Little Ones',    'baby-children',  true, 1, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'specialty-lifestyle'), 'Garden & Patio', 'outdoor-living', true, 2, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'specialty-lifestyle'), 'Festive Picks',  'christmas-shop', true, 3, NOW(), NOW()),
  ((SELECT id FROM categories WHERE slug = 'specialty-lifestyle'), 'Pet Essentials', 'pet-products',   true, 4, NOW(), NOW())
ON CONFLICT (slug) DO UPDATE
  SET name = EXCLUDED.name,
      parent_id = EXCLUDED.parent_id,
      sort_order = EXCLUDED.sort_order,
      updated_at = NOW();

-- Ensure sequence catches up after any historical manual ID inserts.
SELECT setval(
  pg_get_serial_sequence('categories', 'id'),
  (SELECT COALESCE(MAX(id), 1) FROM categories),
  true
);

COMMIT;


-- =============================================================
-- VERIFY: What Screen Shows vs What Backend Uses
-- =============================================================
-- Run this query to confirm the mapping:
--
-- SELECT
--   p.name AS "Screen Category (Col A)",
--   c.name AS "Screen Sub-Category (Col B)",
--   p.slug AS "GCS Path (Col C)",
--   c.slug AS "GCS Sub-Path (Col D)"
-- FROM categories c
-- JOIN categories p ON c.parent_id = p.id
-- ORDER BY p.sort_order, c.sort_order;
