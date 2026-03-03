"""Shared Pydantic models for the site discovery / context / task-generation pipeline."""

from datetime import datetime

from pydantic import BaseModel, Field


class DiscoveredSite(BaseModel):
    """A travel site discovered via search or seed list."""

    url: str
    domain: str
    name: str
    source: str  # e.g. "seed", "search:flight booking websites"
    travel_categories: list[str] = Field(default_factory=list)
    verification_reasoning: str = ""
    confidence: float = 0.0
    discovered_at: datetime = Field(default_factory=datetime.utcnow)


class DiscoverySummary(BaseModel):
    """Top-level wrapper for discovered_sites.json."""

    total_candidates: int = 0
    verified_count: int = 0
    sites: list[DiscoveredSite] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class PageInfo(BaseModel):
    """Information extracted from a single crawled page."""

    url: str
    title: str = ""
    description: str = ""
    features: list[str] = Field(default_factory=list)
    forms_detected: list[str] = Field(default_factory=list)
    nav_links: list[str] = Field(default_factory=list)


class SiteContext(BaseModel):
    """Aggregated context about a travel site after crawling."""

    url: str
    domain: str
    name: str
    travel_categories: list[str] = Field(default_factory=list)
    site_purpose: str = ""
    key_features: list[str] = Field(default_factory=list)
    booking_types: list[str] = Field(default_factory=list)
    has_search_form: bool = False
    has_filters: bool = False
    has_price_display: bool = False
    sample_pages: list[PageInfo] = Field(default_factory=list)
    crawl_timestamp: datetime = Field(default_factory=datetime.utcnow)


class SiteContextSummary(BaseModel):
    """Top-level wrapper for site_contexts.json."""

    total_sites: int = 0
    contexts: list[SiteContext] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class GeneratedTasksSummary(BaseModel):
    """Top-level wrapper for generated_tasks.json."""

    total_tasks: int = 0
    sites_processed: int = 0
    tasks: list[dict] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
