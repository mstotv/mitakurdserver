from aiogram import Router, types, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.database import (
    activate_subscription, get_payment, update_payment_status, 
    update_setting, get_setting, get_all_users, cancel_subscription
)
from bot.config import ADMIN_ID
import asyncio

router = Router()

class AdminStates(StatesGroup):
    waiting_for_broadcast = State()
    waiting_for_price = State()
    waiting_for_wallets = State()

@router.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    
    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="👥 إدارة المستخدمين", callback_data="admin_users")],
        [types.InlineKeyboardButton(text="💰 ضبط الأسعار", callback_data="admin_prices"), types.InlineKeyboardButton(text="💳 ضبط المحافظ", callback_data="admin_wallets")],
        [types.InlineKeyboardButton(text="📢 إرسال برودكاست", callback_data="admin_broadcast")],
        [types.InlineKeyboardButton(text="🔄 تبديل التجربة المجانية", callback_data="admin_toggle_trial")],
        [types.InlineKeyboardButton(text="❌ إغلاق القائمة", callback_data="admin_close")]
    ])
    await message.answer("🛠 **لوحة التحكم الإدارية - MitaKurd**\n\nيرجى اختيار القسم المطلوب إدارته:", reply_markup=kb)

@router.callback_query(F.data == "admin_close")
async def close_admin(callback: types.CallbackQuery):
    await callback.message.delete()

# --- Payment Approval ---
@router.callback_query(F.data.startswith("approve_"))
async def approve_payment(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    payment = await get_payment(payment_id)
    
    if payment['status'] != 'pending':
        await callback.answer("⚠️ تم اتخاذ إجراء مسبق على هذا الطلب.")
        return

    days = 30 if payment['plan_type'] == 'monthly' else 365
    await activate_subscription(payment['user_id'], days, payment['plan_type'])
    await update_payment_status(payment_id, 'approved')
    
    await callback.message.edit_caption(caption=callback.message.caption + "\n\n✅ **تم القبول وتفعيل الاشتراك.**")
    await callback.bot.send_message(payment['user_id'], "🎉 **تهانينا!** تم قبول طلبك وتفعيل اشتراكك بنجاح. يمكنك الآن استخدام البوت بالكامل.")

@router.callback_query(F.data.startswith("reject_"))
async def reject_payment(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    payment = await get_payment(payment_id)
    
    await update_payment_status(payment_id, 'rejected')
    await callback.message.edit_caption(caption=callback.message.caption + "\n\n❌ **تم رفض الطلب.**")
    await callback.bot.send_message(payment['user_id'], "❌ نعتذر، تم رفض طلب اشتراكك. يرجى التأكد من عملية التحويل والتواصل مع الدعم.")

# --- Prices & Wallets ---
@router.callback_query(F.data == "admin_prices")
async def edit_prices_menu(callback: types.CallbackQuery):
    m = await get_setting('monthly_price')
    a = await get_setting('annual_price')
    await callback.message.edit_text(
        f"💰 **الأسعار الحالية:**\nالشهرية: {m}$\nالسنوية: {a}$\n\nاختر ما تريد تعديله:",
        reply_markup=types.InlineKeyboardMarkup(inline_keyboard=[
            [types.InlineKeyboardButton(text="تعديل السعر الشهري", callback_data="set_price_monthly")],
            [types.InlineKeyboardButton(text="تعديل السعر السنوي", callback_data="set_price_annual")],
            [types.InlineKeyboardButton(text="🔙 عودة", callback_data="admin_back")]
        ])
    )

@router.callback_query(F.data.startswith("set_price_"))
async def prompt_price(callback: types.CallbackQuery, state: FSMContext):
    plan = "monthly" if "monthly" in callback.data else "annual"
    await state.update_data(edit_plan=plan)
    await callback.message.answer(f"أرسل السعر الجديد لباقة {plan} (أرقام فقط):")
    await state.set_state(AdminStates.waiting_for_price)

@router.message(AdminStates.waiting_for_price, F.text.isdigit())
async def update_price_process(message: types.Message, state: FSMContext):
    data = await state.get_data()
    plan = data['edit_plan']
    await update_setting(f"{plan}_price", message.text)
    await message.answer(f"✅ تم تحديث سعر الباقة {plan} إلى {message.text}$")
    await state.clear()

# --- Broadcast ---
@router.callback_query(F.data == "admin_broadcast")
async def start_broadcast(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.answer("أرسل الآن الرسالة التي تريد نشرها (نص، صورة، فيديو، أو روابط):")
    await state.set_state(AdminStates.waiting_for_broadcast)

@router.message(AdminStates.waiting_for_broadcast)
async def process_broadcast(message: types.Message, state: FSMContext, bot: Bot):
    users = await get_all_users()
    count = 0
    await message.answer(f"⏳ جاري النشر لـ {len(users)} مستخدم...")
    
    for user in users:
        try:
            await bot.copy_message(chat_id=user['user_id'], from_chat_id=message.chat.id, message_id=message.message_id)
            count += 1
            await asyncio.sleep(0.05) # Rate limiting
        except Exception: pass
        
    await message.answer(f"✅ اكتمل النشر! تم الإرسال بنجاح لـ {count} مستخدم.")
    await state.clear()

# --- User List ---
@router.callback_query(F.data == "admin_users")
async def list_users(callback: types.CallbackQuery):
    users = await get_all_users()
    text = "👥 **قائمة المستخدمين:**\n\n"
    for u in users[:20]: # Show first 20
        text += f"👤 {u['full_name']} | ID: `{u['user_id']}`\n"
    
    await callback.message.edit_text(text, parse_mode="Markdown")

@router.callback_query(F.data == "admin_wallets")
async def edit_wallets_prompt(callback: types.CallbackQuery, state: FSMContext):
    current = await get_setting('wallets')
    await callback.message.answer(f"المحافظ الحالية:\n`{current}`\n\nأرسل النص الجديد للمحافظ (يمكنك استخدام أسطر متعددة):")
    await state.set_state(AdminStates.waiting_for_wallets)

@router.message(AdminStates.waiting_for_wallets)
async def update_wallets_process(message: types.Message, state: FSMContext):
    await update_setting('wallets', message.text)
    await message.answer("✅ تم تحديث بيانات المحافظ بنجاح.")
    await state.clear()

@router.callback_query(F.data == "admin_toggle_trial")
async def toggle_trial(callback: types.CallbackQuery):
    current = await get_setting('trial_enabled')
    new_val = "true" if current == "false" else "false"
    await update_setting('trial_enabled', new_val)
    status_str = "مفعلة ✅" if new_val == "true" else "معطلة ❌"
    await callback.answer(f"تم تغيير حالة التجربة المجانية إلى: {status_str}", show_alert=True)

@router.callback_query(F.data == "admin_back")
async def admin_back(callback: types.CallbackQuery):
    await admin_panel(callback.message)
