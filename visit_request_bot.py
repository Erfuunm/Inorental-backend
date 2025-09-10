import os
import logging
import datetime
import threading
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters

# Telegram bot token and group chat id
TELEGRAM_BOT_TOKEN = '8014991619:AAEsx23YPUN3v9mInD-CAXT-7pNIELSbCfU'
TELEGRAM_GROUP_ID = -4940627097

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Visit status choices
VISIT_STATUS_REQUESTED = 'requested'
VISIT_STATUS_ACCEPTED = 'accepted'
VISIT_STATUS_REJECTED = 'rejected'
VISIT_STATUS_FOLLOW_UP = 'follow_up'

def send_booking_to_group(booking_id):
    import django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'inorental.settings')
    django.setup()
    from core.models import Booking, send_booking_to_telegram
    try:
        booking = Booking.objects.select_related('property', 'guest').get(booking_id=booking_id)
        print(f"send_booking_to_group called with booking_id={booking_id}")
        # Use the existing synchronous function to send the message and update the booking
        send_booking_to_telegram(booking)
        print("Message sent successfully.")
    except Exception as e:
        print(f"Failed to send booking notification: {e}")

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    import django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'inorental.settings')
    django.setup()
    from core.models import Booking
    query = update.callback_query
    data = query.data
    action, booking_id = data.split('_', 1)
    booking = Booking.objects.filter(booking_id=booking_id).first()
    if not booking:
        await query.answer('Booking not found.')
        return
    if action == 'accept':
        booking.status = 'accepted'
        booking.save(update_fields=['status'])
        # Mark the property as unavailable for the booking period
        from core.models import Availability
        try:
            logger.info(f"Attempting to create Availability: property={booking.property}, start_date={booking.check_in_date}, end_date={booking.check_out_date}")
            Availability.objects.create(
                property=booking.property,
                start_date=booking.check_in_date,
                end_date=booking.check_out_date,
                is_available=False
            )
            logger.info("Availability created successfully.")
        except Exception as e:
            logger.error(f"Failed to create Availability: {e}")
        await query.edit_message_text(f"✅ Booking accepted.")
    elif action == 'reject':
        booking.status = 'rejected'
        booking.save(update_fields=['status'])
        await query.edit_message_text(f"❌ Booking rejected.")
    elif action == 'followup':
        # Set a flag or field to indicate follow-up is needed (optional)
        await query.answer('Follow-up will repeat daily until accepted or rejected.')
        # Start/resume follow-up thread
        threading.Thread(target=repeat_followup_until_resolved, args=(booking.booking_id,), daemon=True).start()
    else:
        await query.answer('Unknown action.')

def repeat_followup_until_resolved(booking_id):
    import django
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'inorental.settings')
    django.setup()
    from core.models import Booking
    from time import sleep
    while True:
        booking = Booking.objects.filter(booking_id=booking_id).first()
        if not booking or booking.status.lower() in ['accepted', 'rejected']:
            break
        send_booking_to_group(booking_id)
        sleep(24 * 60 * 60)  # Wait 1 day

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text('Visit Request Bot is running.')

async def visits_test_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message and update.message.text.strip().lower() == 'visits':
        test_property = 'Test Property Name'
        message = f"\U0001F4CD <b>New Booking Request</b>\n<b>Property:</b> {test_property}"
        keyboard = [
            [
                InlineKeyboardButton('✅ Accept', callback_data='accept_test'),
                InlineKeyboardButton('❌ Reject', callback_data='reject_test'),
                InlineKeyboardButton('🔁 Follow Up', callback_data='followup_test')
            ]
        ]
        await context.bot.send_message(
            chat_id=TELEGRAM_GROUP_ID,
            text=message,
            parse_mode='HTML',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        print("Test message sent to group.")

async def main():
    application = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), visits_test_handler))
    await application.initialize()
    await application.start()
    print("Bot started. Press Ctrl+C to stop.")
    try:
        import asyncio
        await asyncio.Event().wait()  # Run forever
    finally:
        await application.stop()
        await application.shutdown()

if __name__ == '__main__':
    import sys
    import asyncio
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    loop = asyncio.get_event_loop()
    if loop.is_running():
        loop.create_task(main())
    else:
        loop.run_until_complete(main()) 