import re
from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from bot.database import (
    is_subscribed, get_setting, add_payment_request, 
    update_payment_status, get_payment, activate_subscription
)
from bot.coolify_api import CoolifyAPI
from bot.config import ADMIN_ID

import logging
logger = logging.getLogger(__name__)

router = Router()
coolify = CoolifyAPI()

class SubscriptionStates(StatesGroup):
    waiting_for_screenshot = State()
    waiting_for_email = State()

@router.callback_query(F.data == "show_plans")
async def show_plans(callback: types.CallbackQuery):
    m_price = await get_setting('monthly_price')
    a_price = await get_setting('annual_price')
    trial_enabled = await get_setting('trial_enabled')
    
    plans_text = (
        "💎 **اختر الباقة المناسبة لمشروعك:**\n\n"
        f"🔹 **الباقة الشهرية**: `{m_price}$` / شهر\n"
        "└ ميزات كاملة + دعم فني\n\n"
        f"🔸 **الباقة السنوية**: `{a_price}$` / سنة\n"
        "└ توفير كبير + دعم الأولوية\n\n"
        "✨ **اختر وسيلة الدفع المناسبة لك أدناه:**"
    )
    
    buttons = [
        [types.InlineKeyboardButton(text="💳 دفع واشتراك (شهري)", callback_data="pay_monthly")],
        [types.InlineKeyboardButton(text="👑 دفع واشتراك (سنوي) - توفير", callback_data="pay_annual")]
    ]
    
    if trial_enabled == "true":
        buttons.append([types.InlineKeyboardButton(text="🎁 تجربة مجانية (3 أيام)", callback_data="start_trial")])
        
    buttons.append([types.InlineKeyboardButton(text="📞 التواصل مع الدعم", url="https://t.me/Mitakurdsupport")])
    
    kb = types.InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.edit_text(plans_text, reply_markup=kb)

@router.callback_query(F.data.startswith("pay_"))
async def process_payment_selection(callback: types.CallbackQuery, state: FSMContext):
    plan_type = "باقة شهرية (30 يوم)" if "monthly" in callback.data else "باقة سنوية (365 يوم)"
    db_plan = "monthly" if "monthly" in callback.data else "annual"
    await state.update_data(plan_type=db_plan)
    
    wallets = await get_setting('wallets')
    payment_text = (
        f"✅ **لقد اخترت: {plan_type}**\n\n"
        "💳 **بوابة الدفع الآمنة**\n"
        "يرجى تحويل المبلغ المطلوب إلى إحدى المحافظ التالية:\n\n"
        f"{wallets}\n\n"
        "⚠️ **ملاحظة هامة:**\n"
        "بعد إتمام التحويل، يرجى إرسال **صورة التحويل (Screenshot)** هنا مباشرة ليتم تفعيل حسابك."
    )
    
    await callback.message.edit_text(payment_text, parse_mode="Markdown")
    await state.set_state(SubscriptionStates.waiting_for_screenshot)

@router.callback_query(F.data == "start_trial")
async def process_trial(callback: types.CallbackQuery):
    from bot.database import activate_subscription, get_setting, get_subscription
    
    # Check if user already used trial
    user_id = callback.from_user.id
    sub = await get_subscription(user_id)
    if sub:
        await callback.answer("❌ لقد استخدمت الفترة التجريبية أو لديك اشتراك مسبق.", show_alert=True)
        return
        
    days = int(await get_setting('trial_days'))
    await activate_subscription(user_id, days, "trial")
    await callback.message.edit_text(f"🎁 تم تفعيل الفترة التجريبية لمدة {days} أيام بنجاح! استمتع بخدماتنا.")

@router.message(SubscriptionStates.waiting_for_screenshot, F.photo)
async def handle_payment_screenshot(message: types.Message, state: FSMContext):
    logger.info(f"Received photo from user {message.from_user.id}")
    data = await state.get_data()
    plan_type = data.get("plan_type", "unknown")
    photo_id = message.photo[-1].file_id
    
    try:
        # Save payment request to DB
        payment_id = await add_payment_request(message.from_user.id, photo_id, plan_type)
        logger.info(f"Payment saved to DB with ID: {payment_id}")
        
        await message.answer("✅ تم استلام صورة التحويل. سيتم مراجعتها من قبل الإدارة وتفعيل حسابك قريباً.")
        
        # Notify Admin
        admin_kb = types.InlineKeyboardMarkup(inline_keyboard=[
            [
                types.InlineKeyboardButton(text="قبول ✅", callback_data=f"approve_{payment_id}"),
                types.InlineKeyboardButton(text="رفض ❌", callback_data=f"reject_{payment_id}")
            ]
        ])
        
        logger.info(f"Sending photo to admin {ADMIN_ID}...")
        await message.bot.send_photo(
            ADMIN_ID,
            photo_id,
            caption=(
                f"🔔 **طلب اشتراك جديد!**\n\n"
                f"👤 المستخدم: {message.from_user.full_name}\n"
                f"🆔 ID: `{message.from_user.id}`\n"
                f"📦 الباقة: {plan_type}\n"
                f"📄 رقم الطلب: {payment_id}"
            ),
            reply_markup=admin_kb
        )
        logger.info("Photo sent to admin successfully.")
    except Exception as e:
        logger.error(f"Error in handle_payment_screenshot: {e}")
        await message.answer("❌ حدث خطأ أثناء إرسال الصورة للأدمن. يرجى المحاولة لاحقاً.")
    
    await state.clear()

@router.message(F.text == "🎁 طلب دعوة Coolify")
async def request_invitation(message: types.Message, state: FSMContext):
    if not await is_subscribed(message.from_user.id):
        await message.answer("❌ يجب أن يكون لديك اشتراك نشط لطلب دعوة.")
        return

    await message.answer("يرجى إدخال البريد الإلكتروني (Email) الذي تريد استلام الدعوة عليه:")
    await state.set_state(SubscriptionStates.waiting_for_email)

@router.message(SubscriptionStates.waiting_for_email)
async def process_email(message: types.Message, state: FSMContext):
    email = message.text.strip()
    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        await message.answer("❌ البريد الإلكتروني غير صحيح. يرجى إدخال إيميل صالح:")
        return

    msg = await message.answer("⏳ جاري إنشاء الدعوة في Coolify...")
    result = await coolify.invite_member(email)
    
    if result["success"]:
        invite_data = result["data"]
        link = invite_data.get("invitation_link") or invite_data.get("link")
        if link:
            await msg.edit_text(f"✅ تم إنشاء الدعوة بنجاح لـ {email}!\n\n🔗 **رابط التفعيل:**\n{link}")
        else:
            await msg.edit_text(f"✅ تم إرسال الدعوة لـ {email}! يرجى فحص إيميلك.")
    else:
        logger.error(f"Invite failure for {email}: {result['error']}")
        await msg.edit_text(f"❌ حدث خطأ أثناء إنشاء الدعوة:\n`{result['error']}`\n\nيرجى التواصل مع الدعم.")
    
    await state.clear()

# --- Admin Handlers for Approval/Rejection ---

@router.callback_query(F.data.startswith("approve_"))
async def approve_payment(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    payment = await get_payment(payment_id)
    
    if not payment:
        await callback.answer("❌ لم يتم العثور على الطلب.")
        return
        
    user_id = payment['user_id']
    plan_type = payment['plan_type']
    days = 30 if plan_type == "monthly" else 365
    
    # 1. Update Payment Status
    await update_payment_status(payment_id, "approved")
    
    # 2. Activate Subscription
    await activate_subscription(user_id, days, plan_type)
    
    # 3. Notify User
    try:
        await callback.bot.send_message(
            user_id,
            "🎉 **مبروك! تم قبول طلب اشتراكك بنجاح.**\n\n"
            f"✅ تم تفعيل الباقة: {plan_type}\n"
            "🚀 يمكنك الآن استخدام زر '🎁 طلب دعوة Coolify' من القائمة الرئيسية."
        )
    except Exception as e:
        logger.error(f"Failed to notify user {user_id}: {e}")
        
    await callback.message.edit_caption(
        caption=callback.message.caption + "\n\n✅ **تم القبول وتفعيل الاشتراك.**"
    )
    await callback.answer("✅ تم القبول بنجاح.")

@router.callback_query(F.data.startswith("reject_"))
async def reject_payment(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    payment = await get_payment(payment_id)
    
    if not payment:
        await callback.answer("❌ لم يتم العثور على الطلب.")
        return
        
    user_id = payment['user_id']
    
    # 1. Update Payment Status
    await update_payment_status(payment_id, "rejected")
    
    # 2. Notify User
    try:
        await callback.bot.send_message(
            user_id,
            "❌ **عذراً، تم رفض طلب اشتراكك.**\n\n"
            "يرجى التأكد من صحة الصورة المحولة أو التواصل مع الدعم الفني للمساعدة."
        )
    except Exception as e:
        logger.error(f"Failed to notify user {user_id}: {e}")
        
    await callback.message.edit_caption(
        caption=callback.message.caption + "\n\n❌ **تم رفض الطلب.**"
    )
    await callback.answer("❌ تم الرفض.")
