#!/usr/bin/env python3
"""
Seed product synonyms for search enhancement
Run: python scripts/seed_synonyms.py
"""

import sys
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import ProductSynonym


def seed_synonyms():
    """Insert common furniture synonyms for testing"""
    
    db: Session = SessionLocal()
    
    try:
        # Define synonym groups for English
        synonym_groups_en = {
            # Furniture types
            "sofa": ["couch", "settee", "lounge", "divan", "sofa bed"],
            "chair": ["seat", "stool", "armchair", "seating", "dining chair"],
            "table": ["desk", "counter", "furniture", "stand", "coffee table"],
            "bed": ["cot", "mattress", "bunk", "double bed", "single bed"],
            "shelf": ["rack", "storage", "cabinet", "shelving", "unit"],
            "cabinet": ["cupboard", "storage", "drawer", "chest", "wardrobe"],
            
            # Materials
            "wood": ["wooden", "timber", "oak", "pine", "material"],
            "leather": ["genuine leather", "faux leather", "leather upholstery"],
            "fabric": ["cloth", "textile", "upholstery", "cushion"],
            "metal": ["steel", "aluminum", "iron", "chrome"],
            
            # Styles
            "modern": ["contemporary", "minimalist", "modern design", "sleek"],
            "classic": ["traditional", "vintage", "timeless", "elegant"],
            "rustic": ["farmhouse", "cottage", "country", "weathered"],
            
            # Colors
            "brown": ["chocolate", "tan", "beige", "caramel"],
            "black": ["dark", "charcoal", "ebony", "midnight"],
            "white": ["cream", "ivory", "off-white", "light"],
            "red": ["crimson", "burgundy", "scarlet", "maroon"],
            "blue": ["navy", "sky blue", "cobalt", "royal blue"],
            
            # Features
            "comfortable": ["cozy", "comfortable", "soft", "cushioned"],
            "spacious": ["large", "spacious", "roomy", "ample"],
            "compact": ["small", "compact", "space-saving", "foldable"],
            "durable": ["sturdy", "durable", "long-lasting", "solid"],
        }
        
        # Define synonym groups for Japanese
        synonym_groups_ja = {
            "ソファ": ["カウチ", "リクライニング", "ソファベッド"],
            "椅子": ["チェア", "座席", "ダイニングチェア"],
            "テーブル": ["机", "デスク", "コーヒーテーブル"],
            "ベッド": ["寝台", "マットレス", "シングルベッド"],
            "棚": ["ラック", "キャビネット", "スッキリ"],
            "木": ["木製", "木材", "木の"],
            "レザー": ["本皮", "革", "合皮"],
            "モダン": ["現代的", "シンプル", "スタイリッシュ"],
            "クラシック": ["古典的", "ビンテージ", "優雅な"],
        }
        
        inserted_count = 0
        skipped_count = 0
        
        print("=" * 60)
        print("Seeding Product Synonyms")
        print("=" * 60)
        
        # Insert English synonyms
        print("\n📝 Adding English synonyms...")
        for term, synonyms in synonym_groups_en.items():
            for synonym in synonyms:
                # Check if already exists
                existing = (
                    db.query(ProductSynonym)
                    .filter(
                        ProductSynonym.normalized_term == term.lower(),
                        ProductSynonym.synonym == synonym.lower(),
                        ProductSynonym.language_code == "en",
                    )
                    .first()
                )
                
                if existing:
                    skipped_count += 1
                    print(f"  ⊘ Already exists: {term} → {synonym}")
                else:
                    record = ProductSynonym(
                        term=term,
                        normalized_term=term.lower(),
                        synonym=synonym,
                        language_code="en",
                        priority=100,
                        is_active=True,
                    )
                    db.add(record)
                    inserted_count += 1
                    print(f"  ✓ Added: {term} → {synonym}")
        
        # Insert Japanese synonyms
        print("\n📝 Adding Japanese synonyms...")
        for term, synonyms in synonym_groups_ja.items():
            for synonym in synonyms:
                # Check if already exists
                existing = (
                    db.query(ProductSynonym)
                    .filter(
                        ProductSynonym.normalized_term == term,
                        ProductSynonym.synonym == synonym,
                        ProductSynonym.language_code == "ja",
                    )
                    .first()
                )
                
                if existing:
                    skipped_count += 1
                    print(f"  ⊘ Already exists: {term} → {synonym}")
                else:
                    record = ProductSynonym(
                        term=term,
                        normalized_term=term,
                        synonym=synonym,
                        language_code="ja",
                        priority=100,
                        is_active=True,
                    )
                    db.add(record)
                    inserted_count += 1
                    print(f"  ✓ Added: {term} → {synonym}")
        
        # Commit all changes
        db.commit()
        
        # Verify
        total = db.query(ProductSynonym).filter(ProductSynonym.is_active.is_(True)).count()
        
        print("\n" + "=" * 60)
        print(f"✓ Synonym seeding complete!")
        print(f"  • Inserted: {inserted_count} new synonyms")
        print(f"  • Skipped: {skipped_count} existing synonyms")
        print(f"  • Total active: {total} synonyms")
        print("=" * 60)
        
    except Exception as e:
        db.rollback()
        print(f"\n✗ Error during seeding: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_synonyms()
