from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import Message, InlineKeyboardButton, InlineKeyboardMarkup
from bot.config import CHANNEL_ID, CHANNEL_LINK, ADMIN_ID

class CheckSubscriptionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Message, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any]
    ) -> Any:
        if not CHANNEL_ID or not CHANNEL_LINK:
            return await handler(event, data)

        # Skip check for admin
        if event.from_user.id == ADMIN_ID:
            return await handler(event, data)

        # Allow payment screenshot submission even if not in channel
        state_obj = data.get("state")
        if state_obj:
            current_state = await state_obj.get_state()
            if current_state == "SubscriptionStates:waiting_for_screenshot":
                return await handler(event, data)

        try:
            member = await event.bot.get_chat_member(chat_id=CHANNEL_ID, user_id=event.from_user.id)
            if member.status in ["member", "administrator", "creator"]:
                return await handler(event, data)
        except Exception:
            pass

        # If not subscribed, send message and stop handling
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="اشترك في القناة أولاً 📢", url=CHANNEL_LINK)],
            [InlineKeyboardButton(text="تم الاشتراك ✅", callback_data="check_subscription")]
        ])
        
        await event.answer(
            "عذراً، يجب عليك الاشتراك في قناة البوت الرسمية لاستخدام الخدمات. 🙏",
            reply_markup=kb
        )
        return
