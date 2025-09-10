import os
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes

# --- CONFIGURATION ---
TELEGRAM_BOT_TOKEN = '8008935191:AAGuR6ShQZ4Gk-H5jLXcLH9Gnr6ifj9KPOU'
BACKEND_URL = 'https://www.skyinorental.com'  # Your deployed backend URL

# --- HELPER FUNCTIONS ---
def get_pending_verifications():
    url = f"{BACKEND_URL}/api/verify/pending/"
    print(f"Making request to: {url}")
    try:
        resp = requests.get(url)
        print(f"Response status: {resp.status_code}")
        print(f"Response content: {resp.text[:500]}")  # First 500 chars
        if resp.status_code == 200:
            data = resp.json()
            # Handle paginated response format
            if 'results' in data:
                verifications = data['results']
                print(f"Found {len(verifications)} verifications (from paginated response)")
                return verifications
            else:
                # Handle direct list format (fallback)
                print(f"Found {len(data)} verifications (direct list)")
                return data
        else:
            print(f"Error: {resp.status_code} - {resp.text}")
            return []
    except Exception as e:
        print(f"Exception occurred: {e}")
        return []

def update_verification_status(verification_id, status):
    url = f"{BACKEND_URL}/api/verify/{verification_id}/status/"
    print(f"Updating verification {verification_id} to status: {status}")
    print(f"Making PATCH request to: {url}")
    
    data = {'status': status}
    try:
        resp = requests.patch(url, json=data)
        print(f"Update response status: {resp.status_code}")
        print(f"Update response content: {resp.text}")
        return resp.status_code == 200
    except Exception as e:
        print(f"Exception during update: {e}")
        return False

def get_file_url(file_field):
    if not file_field:
        return None
    if file_field.startswith('http'):
        return file_field
    return f"{BACKEND_URL}{file_field}"

# --- BOT HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Welcome! Use /pending to see pending verifications.")

async def pending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    verifications = get_pending_verifications()
    if not verifications:
        await update.message.reply_text("No pending verifications.")
        return
    for v in verifications:
        text = (
            f"<b>Full Name:</b> {v['full_name']}\n"
            f"<b>Urgent Contact:</b> {v['urgent_contact_number']}\n"
            f"<b>Reference 1:</b> {v['reference_person_1']}\n"
            f"<b>Reference 2:</b> {v['reference_person_2']}\n"
            f"<b>Status:</b> {v['status']}\n"
        )
        # Prepare file links
        files = []
        for label, field in [
            ("ID Card 1", v.get('id_card_1')),
            ("ID Card 2", v.get('id_card_2')),
            ("Employment/Income Proof", v.get('employment_income_proof')),
            ("Rental History", v.get('rental_history')),
        ]:
            url = get_file_url(field)
            if url:
                files.append(f"<b>{label}:</b> <a href='{url}'>Download</a>")
        if files:
            text += '\n' + '\n'.join(files)
        keyboard = [
            [
                InlineKeyboardButton("Accept", callback_data=f"accept_{v['id']}"),
                InlineKeyboardButton("Reject", callback_data=f"reject_{v['id']}")
            ]
        ]
        await update.message.reply_text(text, parse_mode='HTML', reply_markup=InlineKeyboardMarkup(keyboard))

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data.startswith('accept_'):
        verification_id = data.split('_')[1]
        success = update_verification_status(verification_id, 'approved')
        if success:
            await query.edit_message_text("✅ Verification accepted.")
        else:
            await query.edit_message_text("❌ Failed to update status.")
    elif data.startswith('reject_'):
        verification_id = data.split('_')[1]
        success = update_verification_status(verification_id, 'rejected')
        if success:
            await query.edit_message_text("❌ Verification rejected.")
        else:
            await query.edit_message_text("❌ Failed to update status.")

def main():
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("pending", pending))
    application.add_handler(CallbackQueryHandler(button))
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main() 