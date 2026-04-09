from faststream.rabbit import RabbitBroker

from app.core.config import get_settings

broker = RabbitBroker(get_settings().rabbit_url)
