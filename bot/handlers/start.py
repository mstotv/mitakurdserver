from aiogram import Router, types, F
from aiogram.filters import CommandStart
from bot.database import is_subscribed, add_user, get_setting
from bot.config import CHANNEL_ID, CHANNEL_LINK

router = Router()

async def get_plans_kb():
    trial_enabled = await get_setting('trial_enabled')
    buttons = [
        [types.InlineKeyboardButton(text="💳 دفع واشتراك (شهري)", callback_data="pay_monthly")],
        [types.InlineKeyboardButton(text="👑 دفع واشتراك (سنوي) - توفير", callback_data="pay_annual")]
    ]
    if trial_enabled == "true":
        buttons.append([types.InlineKeyboardButton(text="🎁 تجربة مجانية (3 أيام)", callback_data="start_trial")])
    
    buttons.append([types.InlineKeyboardButton(text="📞 التواصل مع الدعم الفني", url="https://t.me/Mitakurdsupport")])
    return types.InlineKeyboardMarkup(inline_keyboard=buttons)

@router.message(CommandStart())
async def start_cmd(message: types.Message):
    await add_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    
    welcome_text = (
        f"👋 أهلاً بك يا {message.from_user.full_name} في **MitaKurd Server**!\n\n"
        "هذا البوت يساعدك على إدارة اشتراكاتك في منصة Coolify والحصول على دعوات Team بشكل آلي.\n\n"
    )
    
    if await is_subscribed(message.from_user.id):
        welcome_text += "✅ اشتراكك **مفعل** حالياً. يمكنك الاستفادة من كافة الخدمات أدناه:"
        kb = types.ReplyKeyboardMarkup(keyboard=[
            [types.KeyboardButton(text="🎁 طلب دعوة Coolify")],
            [types.KeyboardButton(text="📊 حالة اشتراكي"), types.KeyboardButton(text="💎 الباقات المتوفرة")]
        ], resize_keyboard=True)
        await message.answer(welcome_text, reply_markup=kb, parse_mode="Markdown")
    else:
        welcome_text += "❌ ليس لديك اشتراك نشط حالياً.\n\n👇 **اختر الباقة المناسبة لك للبدء:**"
        kb = await get_plans_kb()
        await message.answer(welcome_text, reply_markup=kb, parse_mode="Markdown")

@router.message(F.text == "💎 الباقات المتوفرة")
@router.message(F.text == "💎 الباقات")
async def show_plans_text(message: types.Message):
    m_price = await get_setting('monthly_price')
    a_price = await get_setting('annual_price')
    plans_text = (
        "📊 **الباقات المتوفرة:**\n\n"
        f"1️⃣ **الباقة الشهرية**: {m_price}$ (30 يوم)\n"
        f"2️⃣ **الباقة السنوية**: {a_price}$ (365 يوم)\n\n"
        "اختر الباقة المناسبة لك لبدء عملية الدفع."
    )
    kb = await get_plans_kb()
    await message.answer(plans_text, reply_markup=kb)

@router.message(F.text == "📊 حالة اشتراكي")
async def check_status(message: types.Message):
    from bot.database import get_subscription
    sub = await get_subscription(message.from_user.id)
    if sub and sub['status'] == 'active':
        await message.answer(f"✅ اشتراكك فعال!\n📦 الباقة: {sub['plan_type']}\n📅 ينتهي في: {sub['expiry_date'].strftime('%Y-%m-%d')}")
    else:
        await message.answer("❌ لا يوجد اشتراك نشط.")
