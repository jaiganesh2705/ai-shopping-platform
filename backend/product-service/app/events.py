"""
Event publishing abstraction for analytics events.
Supports: log-only, Google Pub/Sub, Kafka.
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("product-service.events")


class BaseEventPublisher:
    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        raise NotImplementedError


class LoggingEventPublisher(BaseEventPublisher):
    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        logger.info("analytics_event type=%s payload=%s", event_type, json.dumps(payload, default=str))


class PubSubEventPublisher(BaseEventPublisher):
    def __init__(self, project_id: str, topic_name: str):
        from google.cloud import pubsub_v1

        self._publisher = pubsub_v1.PublisherClient()
        self._topic_path = self._publisher.topic_path(project_id, topic_name)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        data = {
            "event_type": event_type,
            "payload": payload,
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
        message = json.dumps(data, default=str).encode("utf-8")
        future = self._publisher.publish(self._topic_path, message, event_type=event_type)
        _ = future.result(timeout=5)


class KafkaEventPublisher(BaseEventPublisher):
    def __init__(self, bootstrap_servers: str, topic_name: str):
        from kafka import KafkaProducer

        self._producer = KafkaProducer(
            bootstrap_servers=[server.strip() for server in bootstrap_servers.split(",") if server.strip()],
            value_serializer=lambda value: json.dumps(value, default=str).encode("utf-8"),
        )
        self._topic_name = topic_name

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        data = {
            "event_type": event_type,
            "payload": payload,
            "published_at": datetime.now(timezone.utc).isoformat(),
        }
        future = self._producer.send(self._topic_name, data)
        _ = future.get(timeout=5)


def _build_publisher() -> BaseEventPublisher:
    mode = os.getenv("EVENT_PUBLISHER", "log").strip().lower()

    if mode == "pubsub":
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip()
        topic_name = os.getenv("ANALYTICS_EVENTS_TOPIC", "analytics-events").strip()
        if not project_id:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT is required for EVENT_PUBLISHER=pubsub")
        return PubSubEventPublisher(project_id=project_id, topic_name=topic_name)

    if mode == "kafka":
        bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "").strip()
        topic_name = os.getenv("KAFKA_ANALYTICS_TOPIC", "analytics-events").strip()
        if not bootstrap_servers:
            raise RuntimeError("KAFKA_BOOTSTRAP_SERVERS is required for EVENT_PUBLISHER=kafka")
        return KafkaEventPublisher(bootstrap_servers=bootstrap_servers, topic_name=topic_name)

    return LoggingEventPublisher()


_publisher: BaseEventPublisher | None = None


def publish_analytics_event(event_type: str, payload: dict[str, Any]) -> None:
    """Publish an analytics event without failing request handling on broker errors."""
    global _publisher

    try:
        if _publisher is None:
            _publisher = _build_publisher()
        _publisher.publish(event_type=event_type, payload=payload)
    except Exception as exc:
        logger.warning("Failed to publish analytics event type=%s error=%s", event_type, str(exc))
