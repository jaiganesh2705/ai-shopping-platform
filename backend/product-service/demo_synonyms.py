#!/usr/bin/env python
"""Demonstrate synonym-powered search"""

import requests
import json

BASE_URL = "http://localhost:8001/api/v1"

def test_search(term, description=""):
    """Test search and display results"""
    response = requests.get(f"{BASE_URL}/search/products?q={term}&limit=3")
    data = response.json()
    
    print(f"\n{'='*70}")
    print(f"Search: '{term.upper()}'{' - ' + description if description else ''}")
    print(f"{'='*70}")
    print(f"Total Results: {data['total_count']}")
    
    if data['items']:
        for i, item in enumerate(data['items'], 1):
            print(f"\n{i}. {item['title']}")
            print(f"   Brand: {item['brand']}")
            print(f"   Price: {item['currency']} {item['price']}")
    else:
        print("No results found")
    
    return data['total_count']

def test_synonyms(term):
    """Show all synonym variations"""
    response = requests.get(f"{BASE_URL}/search/synonyms?term={term}")
    data = response.json()
    
    print(f"\n{'='*70}")
    print(f"SYNONYMS for '{term.upper()}'")
    print(f"{'='*70}")
    print(f"Original: {data['original_term']}")
    print(f"All variations: {', '.join(data['all_terms'])}")
    print(f"Total: {data['synonym_count']} variations")

# Test comprehensive search scenarios
print("\n" + "="*70)
print("PRODUCT SYNONYM SYSTEM DEMONSTRATION")
print("="*70)

# Test 1: Furniture Types
print("\n\n### FURNITURE TYPE SEARCHES ###")
test_search("chair", "looking for sitting furniture")
test_search("sofa", "looking for lounge seating")
test_search("bed", "looking for sleep furniture")
test_search("table", "looking for dining surfaces")
test_search("cabinet", "looking for storage furniture")

# Test 2: Synonym Variations
print("\n\n### SYNONYM EXPANSION EXAMPLES ###")
test_synonyms("chair")
test_synonyms("sofa")
test_synonyms("modern")
test_synonyms("comfortable")

# Test 3: Material Search
print("\n\n### MATERIAL SEARCHES ###")
test_search("wood", "wooden furniture")
test_search("leather", "leather seating")
test_search("fabric", "fabric upholstery")
test_search("metal", "metal furniture")

# Test 4: Style Search
print("\n\n### STYLE SEARCHES ###")
test_search("modern", "contemporary style")
test_search("classic", "traditional style")
test_search("rustic", "country style")

# Test 5: Feature Search
print("\n\n### FEATURE SEARCHES ###")
test_search("comfortable", "comfort features")
test_search("spacious", "large furniture")
test_search("compact", "small furniture")
test_search("durable", "sturdy furniture")

# Test 6: Color Search
print("\n\n### COLOR SEARCHES ###")
test_search("brown", "brown furniture")
test_search("black", "black furniture")
test_search("white", "white furniture")

# Test 7: Complex Searches
print("\n\n### COMPLEX MULTI-TERM SEARCHES ###")
test_search("comfortable sofa", "comfortable seating")
test_search("modern chair", "modern seating")
test_search("leather couch", "leather seating with couch synonym")

print("\n" + "="*70)
print("✓ SYNONYM SEARCH SYSTEM DEMONSTRATION COMPLETE")
print("="*70)
