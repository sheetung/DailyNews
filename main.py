from __future__ import annotations

import base64
import logging

import httpx
from langbot_plugin.api.definition.plugin import BasePlugin
from langbot_plugin.api.entities.builtin.platform.message import Image, MessageChain
from langbot_plugin.api.entities.schedule import ScheduledTaskContext


logger = logging.getLogger(__name__)
SCHEDULE_KEY = "daily-news"
DEFAULT_CRON = "0 8 * * *"
MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_SOURCES = (
    "https://60s.viki.moe/v2/60s?encoding=image",
    "https://uapis.cn/api/v1/daily/news-image",
)
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}


class DailyNews(BasePlugin):
    def _recipient(self) -> tuple[str, str, str]:
        config = self.get_config()
        return (
            str(config.get("bot_uuid") or "").strip(),
            str(config.get("zaobao_target_type") or "group").strip(),
            str(config.get("zaobao_target_id") or "").strip(),
        )

    async def initialize(self) -> None:
        config = self.get_config()
        bot_uuid, target_type, target_id = self._recipient()
        result = await self.schedules.upsert(
            SCHEDULE_KEY,
            name="每日早报",
            description="向插件配置的会话发送每日早报图片",
            schedule_type="cron",
            cron_expression=str(config.get("zaobao_cron") or DEFAULT_CRON).strip() or DEFAULT_CRON,
            timezone="Asia/Shanghai",
            misfire_policy="skip",
            enabled=bool(bot_uuid and target_id and target_type in {"group", "person"}),
        )
        if not result["ok"]:
            logger.warning("每日早报定时任务注册失败：%s", result.get("error", {}).get("message", "未知错误"))

    @BasePlugin.schedule_handler(SCHEDULE_KEY)
    async def deliver(self, context: ScheduledTaskContext) -> dict[str, bool]:
        bot_uuid, target_type, target_id = self._recipient()
        if not bot_uuid or not target_id or target_type not in {"group", "person"}:
            raise RuntimeError("请先在每日早报插件中配置发送机器人和接收目标。")
        image = await fetch_news_image()
        await self.send_message(bot_uuid, target_type, target_id, MessageChain([image]))
        return {"sent": True}


async def fetch_news_image() -> Image:
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        for source in IMAGE_SOURCES:
            try:
                async with client.stream("GET", source) as response:
                    response.raise_for_status()
                    mime_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if mime_type not in IMAGE_TYPES:
                        raise ValueError("响应不是支持的图片格式")
                    image = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(image) + len(chunk) > MAX_IMAGE_BYTES:
                            raise ValueError("图片大小超过 5 MiB")
                        image.extend(chunk)
                    if not image:
                        raise ValueError("图片内容为空")
                    encoded = base64.b64encode(image).decode("ascii")
                    return Image(base64=f"data:{mime_type};base64,{encoded}")
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("早报图片源不可用 %s：%s", source, exc)
    raise RuntimeError("早报图片获取失败，两个图片源均未返回可用图片。")
