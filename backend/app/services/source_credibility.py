"""Source Credibility Classifier — evaluates the trustworthiness of evidence sources.

Classifies sources into categories and assigns credibility scores.
Source credibility is a SEPARATE signal from temporal freshness.
"""

from typing import Dict, Optional
from urllib.parse import urlparse

from app.core.logging import get_logger
from app.models.schemas import SourceType

logger = get_logger("source_credibility")


# ──────────────────────────────────────────────
# Configurable domain-priority rules
# ──────────────────────────────────────────────

# Domains mapped to source types and base credibility scores.
# These are engineering defaults, NOT scientifically validated.
DOMAIN_RULES: Dict[str, tuple] = {
    # Official primary sources
    "python.org": (SourceType.OFFICIAL_PRIMARY, 0.95),
    "pypi.org": (SourceType.OFFICIAL_PRIMARY, 0.90),
    "react.dev": (SourceType.OFFICIAL_PRIMARY, 0.95),
    "nodejs.org": (SourceType.OFFICIAL_PRIMARY, 0.95),
    "fastapi.tiangolo.com": (SourceType.OFFICIAL_PRIMARY, 0.95),
    "docs.djangoproject.com": (SourceType.OFFICIAL_PRIMARY, 0.93),
    "vuejs.org": (SourceType.OFFICIAL_PRIMARY, 0.93),
    "angular.dev": (SourceType.OFFICIAL_PRIMARY, 0.93),
    "go.dev": (SourceType.OFFICIAL_PRIMARY, 0.93),
    "rust-lang.org": (SourceType.OFFICIAL_PRIMARY, 0.93),

    # Major tech companies (official documentation)
    "developer.mozilla.org": (SourceType.DOCUMENTATION, 0.92),
    "docs.microsoft.com": (SourceType.DOCUMENTATION, 0.90),
    "learn.microsoft.com": (SourceType.DOCUMENTATION, 0.90),
    "cloud.google.com": (SourceType.DOCUMENTATION, 0.90),
    "docs.aws.amazon.com": (SourceType.DOCUMENTATION, 0.90),
    "developer.apple.com": (SourceType.DOCUMENTATION, 0.90),
    "docs.github.com": (SourceType.DOCUMENTATION, 0.88),
    "docs.docker.com": (SourceType.DOCUMENTATION, 0.88),
    "kubernetes.io": (SourceType.DOCUMENTATION, 0.90),
    "nvidia.com": (SourceType.DOCUMENTATION, 0.88),
    "microsoft.com": (SourceType.DOCUMENTATION, 0.85),

    # Government
    "gov.uk": (SourceType.GOVERNMENT, 0.90),
    "usa.gov": (SourceType.GOVERNMENT, 0.90),
    "europa.eu": (SourceType.GOVERNMENT, 0.90),

    # Academic / Research
    "arxiv.org": (SourceType.ACADEMIC, 0.85),
    "aclanthology.org": (SourceType.ACADEMIC, 0.85),
    "scholar.google.com": (SourceType.ACADEMIC, 0.80),
    "ieee.org": (SourceType.ACADEMIC, 0.85),
    "acm.org": (SourceType.ACADEMIC, 0.85),
    "nature.com": (SourceType.ACADEMIC, 0.88),
    "science.org": (SourceType.ACADEMIC, 0.88),

    # Reputable news / tech publications
    "reuters.com": (SourceType.REPUTABLE_NEWS, 0.82),
    "bbc.com": (SourceType.REPUTABLE_NEWS, 0.80),
    "bbc.co.uk": (SourceType.REPUTABLE_NEWS, 0.80),
    "nytimes.com": (SourceType.REPUTABLE_NEWS, 0.80),
    "theverge.com": (SourceType.REPUTABLE_NEWS, 0.75),
    "arstechnica.com": (SourceType.REPUTABLE_NEWS, 0.78),
    "wired.com": (SourceType.REPUTABLE_NEWS, 0.75),
    "techcrunch.com": (SourceType.REPUTABLE_NEWS, 0.73),

    # Technical publications
    "github.com": (SourceType.TECHNICAL_PUBLICATION, 0.75),
    "npmjs.com": (SourceType.TECHNICAL_PUBLICATION, 0.80),
    "crates.io": (SourceType.TECHNICAL_PUBLICATION, 0.80),
    "rubygems.org": (SourceType.TECHNICAL_PUBLICATION, 0.78),

    # Community
    "stackoverflow.com": (SourceType.COMMUNITY, 0.65),
    "reddit.com": (SourceType.COMMUNITY, 0.45),
    "medium.com": (SourceType.COMMUNITY, 0.50),
    "dev.to": (SourceType.COMMUNITY, 0.50),
    "hashnode.dev": (SourceType.COMMUNITY, 0.48),
    "quora.com": (SourceType.COMMUNITY, 0.40),
    "wikipedia.org": (SourceType.COMMUNITY, 0.70),
}

# Government TLD patterns
GOV_TLDS = [".gov", ".gov.uk", ".gov.au", ".gov.in", ".gc.ca", ".gob.mx"]
# Academic TLD patterns
EDU_TLDS = [".edu", ".ac.uk", ".edu.au"]


class SourceCredibilityClassifier:
    """Classifies evidence sources and assigns credibility scores.

    Credibility is a SEPARATE signal from temporal freshness.
    These are configurable engineering defaults, NOT research findings.
    """

    def __init__(self, custom_rules: Optional[Dict[str, tuple]] = None):
        self.rules = {**DOMAIN_RULES}
        if custom_rules:
            self.rules.update(custom_rules)

    def classify(self, url: str, displayed_source: str = "") -> tuple:
        """Classify a URL and return (SourceType, credibility_score, source_domain).

        Args:
            url: The evidence URL.
            displayed_source: Optional displayed link text from search results.

        Returns:
            Tuple of (SourceType, credibility_score: float, source_domain: str)
        """
        domain = self._extract_domain(url)

        # Check exact domain match first
        for rule_domain, (source_type, score) in self.rules.items():
            if domain == rule_domain or domain.endswith(f".{rule_domain}"):
                logger.debug(f"Domain {domain} matched rule {rule_domain}: {source_type}, {score}")
                return source_type, score, domain

        # Check TLD patterns
        for tld in GOV_TLDS:
            if domain.endswith(tld):
                return SourceType.GOVERNMENT, 0.85, domain

        for tld in EDU_TLDS:
            if domain.endswith(tld):
                return SourceType.ACADEMIC, 0.80, domain

        # Fallback: unknown source
        return SourceType.UNKNOWN, 0.40, domain

    def _extract_domain(self, url: str) -> str:
        """Extract the domain from a URL."""
        try:
            parsed = urlparse(url)
            domain = parsed.hostname or ""
            # Remove www. prefix
            if domain.startswith("www."):
                domain = domain[4:]
            return domain.lower()
        except Exception:
            return ""
