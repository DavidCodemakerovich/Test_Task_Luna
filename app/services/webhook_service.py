import asyncio

import aiohttp

from app.core.config import get_settings


class WebhookDeliveryError(Exception):
    pass


async def send_webhook_with_retry(url: str, payload: dict) -> None:
    settings = get_settings()
    timeout = aiohttp.ClientTimeout(total=settings.webhook_timeout_seconds)

    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(url, json=payload) as response:
                    if 200 <= response.status < 300:
                        return
                    raise WebhookDeliveryError(f"Webhook returned status {response.status}")
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt < 3:
                await asyncio.sleep(2 ** (attempt - 1))

    raise WebhookDeliveryError(str(last_error))
