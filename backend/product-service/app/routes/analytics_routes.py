"""
Search Analytics and Logging Routes
Logs user searches, tracks intent detection, and provides search insights
"""

import logging
from typing import Optional, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, desc
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import SearchQuery, UserSearchHistory, Product
from app.schemas import (
    LogSearchRequest,
    SearchHistoryResponse,
    SearchQueryAnalytics,
    TrendingSearchesResponse,
)

logger = logging.getLogger("product-service.analytics")
router = APIRouter(prefix="/api/v1/analytics", tags=["search-analytics"])


@router.post("/search-log")
def log_search_query(
    request: LogSearchRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """
    Log a user search query for analytics and personalization.
    Called by frontend after search results are displayed.
    """
    try:
        # 1. Log to user_search_history (for personalization)
        history = UserSearchHistory(
            user_id=request.user_id,
            query_text=request.query_text.lower().strip(),
            intent=request.intent,
            result_count=request.result_count,
            clicked_product_id=request.clicked_product_id,
            dwell_time_ms=request.dwell_time_ms,
            session_id=request.session_id,
        )
        db.add(history)

        # 2. Update or create search_queries aggregate
        search_query = db.query(SearchQuery).filter(
            SearchQuery.query_text == request.query_text.lower().strip()
        ).first()

        if search_query:
            # Update existing query stats
            search_query.search_count += 1
            search_query.detected_intent = request.intent or search_query.detected_intent
            search_query.result_count_avg = (
                (search_query.result_count_avg or 0) * (search_query.search_count - 1)
                + request.result_count
            ) / search_query.search_count
            if request.clicked_product_id:
                search_query.top_clicked_product_id = request.clicked_product_id
            search_query.last_searched_at = func.now()

            # Mark as trending if searched 5+ times in last 24 hours
            recent_searches = db.query(func.count(UserSearchHistory.id)).filter(
                UserSearchHistory.query_text == request.query_text.lower().strip(),
                UserSearchHistory.created_at >= func.now() - func.interval('24 hours'),
            ).scalar()
            search_query.is_trending = recent_searches >= 5
        else:
            # Create new search query entry
            search_query = SearchQuery(
                query_text=request.query_text.lower().strip(),
                detected_intent=request.intent,
                search_count=1,
                result_count_avg=float(request.result_count),
                top_clicked_product_id=request.clicked_product_id,
                is_trending=False,
            )
            db.add(search_query)

        db.commit()
        logger.info(f"Logged search: query={request.query_text}, intent={request.intent}, results={request.result_count}")
        return {"status": "logged"}

    except Exception as e:
        db.rollback()
        logger.error(f"Error logging search: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user-search-history/{user_id}")
def get_user_search_history(
    user_id: int,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get search history for a specific user (for personalization)"""
    try:
        total = db.query(func.count(UserSearchHistory.id)).filter(
            UserSearchHistory.user_id == user_id
        ).scalar()

        histories = db.query(UserSearchHistory).filter(
            UserSearchHistory.user_id == user_id
        ).order_by(
            UserSearchHistory.created_at.desc()
        ).limit(limit).offset(offset).all()

        return {
            "total_count": total,
            "limit": limit,
            "offset": offset,
            "items": [SearchHistoryResponse.from_orm(h) for h in histories],
        }

    except Exception as e:
        logger.error(f"Error fetching user search history: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/trending-searches")
def get_trending_searches(
    limit: int = 10,
    db: Session = Depends(get_db),
) -> TrendingSearchesResponse:
    """Get trending search queries (most searched in last 24 hours)"""
    try:
        trending = db.query(SearchQuery).filter(
            SearchQuery.is_trending == True
        ).order_by(
            SearchQuery.search_count.desc()
        ).limit(limit).all()

        return TrendingSearchesResponse(
            trending=[SearchQueryAnalytics.from_orm(t) for t in trending],
            total_count=len(trending),
        )

    except Exception as e:
        logger.error(f"Error fetching trending searches: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search-analytics/{query}")
def get_search_analytics(
    query: str,
    db: Session = Depends(get_db),
) -> Optional[SearchQueryAnalytics]:
    """Get analytics for a specific search query"""
    try:
        search_query = db.query(SearchQuery).filter(
            func.lower(SearchQuery.query_text) == query.lower().strip()
        ).first()

        if not search_query:
            raise HTTPException(status_code=404, detail="Search query not found")

        return SearchQueryAnalytics.from_orm(search_query)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching search analytics: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search-suggestions")
def get_search_suggestions(
    partial_query: str,
    limit: int = 10,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Get autocomplete suggestions based on previous searches.
    Suggests trending queries that start with partial_query
    """
    try:
        suggestions = db.query(SearchQuery.query_text).filter(
            SearchQuery.query_text.ilike(f"{partial_query.lower().strip()}%"),
            SearchQuery.is_trending == True,
        ).order_by(
            SearchQuery.search_count.desc()
        ).limit(limit).all()

        return {
            "suggestions": [s[0] for s in suggestions],
            "count": len(suggestions),
        }

    except Exception as e:
        logger.error(f"Error fetching search suggestions: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/low-result-queries")
def get_low_result_queries(
    threshold: int = 2,
    limit: int = 20,
    db: Session = Depends(get_db),
) -> dict[str, any]:
    """
    Get search queries that return very few results.
    Useful for identifying gaps in product catalog
    """
    try:
        low_result_queries = db.query(SearchQuery).filter(
            SearchQuery.result_count_avg <= threshold
        ).order_by(
            SearchQuery.search_count.desc()
        ).limit(limit).all()

        return {
            "low_result_queries": [
                {
                    "query": q.query_text,
                    "result_count_avg": float(q.result_count_avg or 0),
                    "search_count": q.search_count,
                    "is_trending": q.is_trending,
                }
                for q in low_result_queries
            ],
            "total": len(low_result_queries),
        }

    except Exception as e:
        logger.error(f"Error fetching low result queries: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
