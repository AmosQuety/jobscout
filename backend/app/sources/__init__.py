"""Job sources: official APIs and published feeds. See docs/SOURCES.md."""
import logging
from typing import Optional

from app.sources.ats import GreenhouseSource, LeverSource
from app.sources.base import JobSource, PoliteClient, RobotsDisallowed, SourceError
from app.sources.reliefweb import ReliefWebSource
from app.sources.remotive import RemotiveSource
from app.sources.rss import RSSSource

logger = logging.getLogger(__name__)

SOURCE_TYPES = {
    cls.type_name: cls
    for cls in (ReliefWebSource, RSSSource, RemotiveSource, GreenhouseSource, LeverSource)
}


def build_source(name: str, config: dict, client: Optional[PoliteClient] = None) -> Optional[JobSource]:
    cls = SOURCE_TYPES.get(config.get('type'))
    if cls is None:
        logger.warning('Unknown source type %r for %s', config.get('type'), name)
        return None
    return cls(name, config, client=client)


__all__ = [
    'JobSource', 'PoliteClient', 'SourceError', 'RobotsDisallowed',
    'SOURCE_TYPES', 'build_source',
]
