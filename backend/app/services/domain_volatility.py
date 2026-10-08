"""Domain Volatility — configurable profiles for how fast knowledge changes in different domains.

These are initial engineering defaults, NOT scientifically validated values.
Keep them configurable.
"""

from typing import Dict, Optional

from app.core.logging import get_logger
from app.models.schemas import DomainVolatility

logger = get_logger("domain_volatility")


# ──────────────────────────────────────────────
# Configurable domain volatility profiles
# ──────────────────────────────────────────────

DOMAIN_PROFILES: Dict[str, DomainVolatility] = {
    "software": DomainVolatility.VERY_HIGH,
    "technology": DomainVolatility.HIGH,
    "products": DomainVolatility.HIGH,
    "regulations": DomainVolatility.HIGH,
    "finance": DomainVolatility.HIGH,
    "medicine": DomainVolatility.MEDIUM,
    "science": DomainVolatility.MEDIUM,
    "politics": DomainVolatility.MEDIUM,
    "geography": DomainVolatility.LOW,
    "history": DomainVolatility.VERY_LOW,
    "mathematics": DomainVolatility.VERY_LOW,
    "physics": DomainVolatility.VERY_LOW,
    "general_knowledge": DomainVolatility.LOW,
}

# Keywords that suggest a domain category
DOMAIN_KEYWORDS: Dict[str, list] = {
    "software": [
        "version", "release", "library", "framework", "sdk", "api",
        "package", "module", "runtime", "compiler", "python", "java",
        "javascript", "react", "angular", "vue", "django", "flask",
        "fastapi", "node", "npm", "pip", "docker", "kubernetes",
        "tensorflow", "pytorch", "aws", "azure", "gcp",
    ],
    "technology": [
        "chip", "processor", "gpu", "hardware", "device", "smartphone",
        "laptop", "server", "cloud", "ai", "machine learning",
        "deep learning", "llm", "transformer",
    ],
    "products": [
        "price", "cost", "model", "specification", "feature",
        "subscription", "plan", "tier", "product",
    ],
    "regulations": [
        "regulation", "law", "policy", "compliance", "gdpr", "hipaa",
        "standard", "requirement", "mandate", "act", "statute",
        "effective date", "enacted",
    ],
    "finance": [
        "stock", "market", "exchange", "rate", "interest",
        "inflation", "gdp", "revenue", "valuation",
    ],
    "medicine": [
        "treatment", "drug", "clinical", "trial", "fda",
        "dosage", "vaccine", "therapy", "diagnosis",
    ],
    "science": [
        "research", "study", "experiment", "discovery",
        "hypothesis", "observation", "peer review",
    ],
    "mathematics": [
        "theorem", "proof", "equation", "formula",
        "constant", "axiom", "conjecture",
    ],
    "physics": [
        "speed of light", "gravity", "quantum", "newton",
        "einstein", "thermodynamic", "relativity",
    ],
}


class DomainVolatilityEstimator:
    """Estimates how volatile a knowledge domain is.

    Used by the temporal risk estimator to decide whether
    real-time verification is necessary.

    These are configurable engineering defaults, NOT research findings.
    """

    def __init__(self, custom_profiles: Optional[Dict[str, DomainVolatility]] = None):
        self.profiles = {**DOMAIN_PROFILES}
        if custom_profiles:
            self.profiles.update(custom_profiles)

    def estimate(self, text: str) -> tuple:
        """Estimate domain volatility from text.

        Args:
            text: Claim or question text.

        Returns:
            Tuple of (domain: str, volatility: DomainVolatility)
        """
        lower = text.lower()
        domain_scores: Dict[str, int] = {}

        for domain, keywords in DOMAIN_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in lower)
            if score > 0:
                domain_scores[domain] = score

        if not domain_scores:
            return "general_knowledge", DomainVolatility.LOW

        # Pick the domain with the most keyword hits
        best_domain = max(domain_scores, key=domain_scores.get)
        volatility = self.profiles.get(best_domain, DomainVolatility.LOW)

        logger.debug(f"Domain estimated: {best_domain} ({volatility}) for: {text[:80]}")
        return best_domain, volatility

    def get_volatility_weight(self, volatility: DomainVolatility) -> float:
        """Convert volatility to a numeric weight (0-1) for scoring.

        Higher weight = faster knowledge change = higher temporal risk.
        """
        weights = {
            DomainVolatility.VERY_HIGH: 1.0,
            DomainVolatility.HIGH: 0.8,
            DomainVolatility.MEDIUM: 0.5,
            DomainVolatility.LOW: 0.25,
            DomainVolatility.VERY_LOW: 0.1,
        }
        return weights.get(volatility, 0.5)
