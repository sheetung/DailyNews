from langbot_plugin.api.definition.components.common.event_listener import EventListener
from langbot_plugin.api.entities import context, events
from langbot_plugin.api.entities.builtin.platform.message import MessageChain, Plain


class TargetLookup(EventListener):
    async def initialize(self) -> None:
        await super().initialize()

        @self.handler(events.PersonMessageReceived)
        @self.handler(events.GroupMessageReceived)
        async def show_target(event_context: context.EventContext) -> None:
            event = event_context.event
            text = "".join(part.text for part in event.message_chain if isinstance(part, Plain))
            if text.split() != ["/zaobao", "bind"]:
                return

            if isinstance(event, events.GroupMessageReceived):
                target_type = "群聊"
                target_id = event.message_event.group.id
            else:
                target_type = "私聊"
                target_id = event.sender_id

            reply = (
                f"会话类型：{target_type}\n"
                f"接收目标 ID：{target_id}\n"
                "请将此 ID 填入「每日早报」的插件配置。"
            )
            await event_context.reply(MessageChain([Plain(text=reply)]))
            event_context.prevent_default()
