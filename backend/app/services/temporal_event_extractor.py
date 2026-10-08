"""Temporal Event Extractor — detects temporal events from evidence text.

Recognizes events like RELEASED, UPDATED, DEPRECATED, REMOVED, REPLACED, etc.
Each event is structured with subject, date, type, and confidence.

v0.3: Core temporal intelligence service.
"""

import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from app.core.logging import get_logger
from app.models.schemas import TemporalEvent, TemporalEventType

logger = get_logger("temporal_event_extractor")

# Event patterns: (regex_pattern, event_type, confidence)
EVENT_PATTERNS = [
    # Release/version events
    (r'(?:version\s+)?(\S+)\s+(?:was\s+)?released\b', TemporalEventType.RELEASED, 0.85),
    (r'(?:released|launches?|ships?)\s+(?:version\s+)?(\S+)', TemporalEventType.RELEASED, 0.80),
    (r'(\S+)\s+is\s+(?:the\s+)?(?:latest|newest|current)\s+(?:stable\s+)?(?:version|release)', TemporalEventType.RELEASED, 0.75),
    # Update events
    (r'updated?\s+(?:to\s+)?(?:version\s+)?(\S+)', TemporalEventType.UPDATED, 0.80),
    (r'(?:upgrade|migration)\s+(?:to\s+)?(?:version\s+)?(\S+)', TemporalEventType.UPDATED, 0.75),
    # Deprecation events
    (r'(\S+)\s+(?:is|was|has been)\s+deprecated', TemporalEventType.DEPRECATED, 0.90),
    (r'deprecated\s+(?:in\s+)?(?:version\s+)?(\S+)', TemporalEventType.DEPRECATED, 0.85),
    (r'(?:deprecating|deprecation\s+of)\s+(\S+)', TemporalEventType.DEPRECATED, 0.85),
    # Removal events
    (r'(\S+)\s+(?:was|has been)\s+removed', TemporalEventType.REMOVED, 0.90),
    (r'removed\s+(?:in\s+)?(?:version\s+)?(\S+)', TemporalEventType.REMOVED, 0.85),
    (r'no\s+longer\s+(?:supported|available|maintained)', TemporalEventType.REMOVED, 0.80),
    # Replacement events
    (r'replaced\s+(?:by|with)\s+(\S+)', TemporalEventType.REPLACED, 0.85),
    (r'(\S+)\s+replaces\s+', TemporalEventType.REPLACED, 0.80),
    (r'use\s+(\S+)\s+instead', TemporalEventType.REPLACED, 0.70),
    # Introduction events
    (r'introduced\s+(?:in\s+)?(?:version\s+)?(\S+)', TemporalEventType.INTRODUCED, 0.80),
    (r'new\s+(?:feature|api|method|function)[\s:]+(\S+)', TemporalEventType.INTRODUCED, 0.70),
    # Discontinuation
    (r'discontinued', TemporalEventType.DISCONTINUED, 0.90),
    (r'end[\s-]?of[\s-]?life', TemporalEventType.DISCONTINUED, 0.90),
    (r'(?:end|cease)\s+support', TemporalEventType.DISCONTINUED, 0.85),
    # Supersession
    (r'superseded\s+by\s+(\S+)', TemporalEventType.SUPERSEDED, 0.90),
    (r'replaced\s+by\s+(\S+)', TemporalEventType.SUPERSEDED, 0.85),
    # Announcements
    (r'announced', TemporalEventType.ANNOUNCED, 0.70),
    # Changes
    (r'changed\s+(?:from|to)', TemporalEventType.CHANGED, 0.75),
    (r'(?:breaking|major)\s+change', TemporalEventType.CHANGED, 0.80),
    # Approval/rejection
    (r'approved', TemporalEventType.APPROVED, 0.75),
    (r'rejected', TemporalEventType.REJECTED, 0.75),
    # Expiration
    (r'expired?', TemporalEventType.EXPIRED, 0.80),
    # Effective date
    (r'(?:became|becomes)\s+effective', TemporalEventType.BECAME_EFFECTIVE, 0.80),
    (r'effective\s+(?:from|as\s+of)', TemporalEventType.BECAME_EFFECTIVE, 0.75),
]

# Date patterns for extracting event dates from text
DATE_PATTERNS = [
    (r'\b(\d{4}-\d{2}-\d{2})\b', '%Y-%m-%d'),
    (r'\b(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4})\b', '%d %B %Y'),
    (r'\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4})\b', None),
    (r'\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4})\b', '%b %Y'),
    (r'\b(Q[1-4]\s+\d{4})\b', None),
    (r'\b(\d{4})\b', '%Y'),
]


class TemporalEventExtractor:
    """Extracts temporal events from evidence text.
    
    Uses pattern-based detection to identify temporal events like
    releases, deprecations, removals, etc. from evidence snippets.
    
    Architecture note: This is a heuristic extractor. It can be replaced
    with an LLM-based or ML-based extractor in future versions.
    """

    def extract_events(
        self,
        text: str,
        source_url: Optional[str] = None,
        source_title: Optional[str] = None,
        subject_hint: Optional[str] = None,
    ) -> List[TemporalEvent]:
        """Extract temporal events from a text snippet.
        
        Args:
            text: The evidence text to analyze.
            source_url: URL of the evidence source.
            source_title: Title of the evidence source.
            subject_hint: Optional subject context (e.g., from claim).
            
        Returns:
            List of detected TemporalEvent objects.
        """
        if not text:
            return []

        events = []
        text_lower = text.lower()
        seen_types = set()

        for pattern, event_type, base_confidence in EVENT_PATTERNS:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                # Avoid duplicate event types from the same text
                if event_type in seen_types:
                    continue
                seen_types.add(event_type)

                # Extract object value from capture group if available
                obj_value = match.group(1) if match.lastindex and match.lastindex >= 1 else None

                # Try to extract a date from the text
                event_date, event_date_text = self._extract_date(text)

                # Determine subject
                subject = subject_hint or self._extract_subject(text, event_type)

                events.append(TemporalEvent(
                    event_id=f"EVT-{uuid.uuid4().hex[:8]}",
                    event_type=event_type,
                    subject=subject,
                    object_value=obj_value,
                    event_date=event_date,
                    event_date_text=event_date_text,
                    source_url=source_url,
                    source_title=source_title,
                    confidence=base_confidence,
                ))

        if events:
            logger.info(f"Extracted {len(events)} events: {[e.event_type.value for e in events]}")

        return events

    def extract_from_evidence_list(
        self,
        evidence_items,
        subject_hint: Optional[str] = None,
    ) -> List[TemporalEvent]:
        """Extract events from a list of EvidenceItem objects."""
        all_events = []
        for ev in evidence_items:
            events = self.extract_events(
                text=ev.snippet,
                source_url=ev.url,
                source_title=ev.title,
                subject_hint=subject_hint,
            )
            all_events.extend(events)
        return all_events

    def _extract_date(self, text: str) -> Tuple[Optional[datetime], Optional[str]]:
        """Try to extract a date from text using common patterns."""
        for pattern, fmt in DATE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1).replace(',', '')
                if fmt:
                    try:
                        dt = datetime.strptime(date_str, fmt)
                        if dt.year < 1990 or dt.year > 2030:
                            continue
                        dt = dt.replace(tzinfo=timezone.utc)
                        return dt, date_str
                    except ValueError:
                        continue
                else:
                    # Handle complex date formats
                    try:
                        from dateutil.parser import parse
                        dt = parse(date_str)
                        if dt.tzinfo is None:
                            dt = dt.replace(tzinfo=timezone.utc)
                        return dt, date_str
                    except Exception:
                        return None, date_str
        return None, None

    def _extract_subject(self, text: str, event_type: TemporalEventType) -> str:
        """Try to extract the subject of the event from text."""
        # Look for capitalized proper nouns or known software names
        words = text.split()
        # Simple heuristic: first capitalized word that isn't a stopword
        stopwords = {'the', 'a', 'an', 'this', 'that', 'it', 'is', 'was', 'has', 'have',
                     'been', 'are', 'were', 'will', 'be', 'to', 'of', 'in', 'on', 'for',
                     'with', 'at', 'by', 'from', 'as', 'and', 'or', 'not', 'no', 'but'}
        for word in words[:10]:
            clean = word.strip('.,;:!?()[]{}')
            if clean and clean[0].isupper() and clean.lower() not in stopwords:
                return clean
        return "Unknown"

    def detect_transition_sequence(
        self,
        events: List[TemporalEvent],
    ) -> List[Tuple[TemporalEventType, TemporalEventType]]:
        """Detect temporal transition patterns like RELEASED -> DEPRECATED -> REMOVED.
        
        Returns list of (from_type, to_type) transitions.
        """
        if len(events) < 2:
            return []

        # Sort by date if available, else by detection order
        sorted_events = sorted(
            events,
            key=lambda e: e.event_date or datetime.max.replace(tzinfo=timezone.utc),
        )

        transitions = []
        for i in range(len(sorted_events) - 1):
            transitions.append((sorted_events[i].event_type, sorted_events[i + 1].event_type))

        return transitions
