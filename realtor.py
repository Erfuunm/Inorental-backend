import openai
import logging
import requests
import re
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from collections import defaultdict

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

client = openai.AzureOpenAI(
    api_key="77qxUGiI5kCwHVU5mYOvnyqEtb7XSpQ54DTM81sOG7E82SwmlEX6JQQJ99BDACHYHv6XJ3w3AAABACOG0vyZ",
    api_version="2025-01-01-preview",
    azure_endpoint="https://azure-sky-gpt.openai.azure.com"
)

conversation_history = defaultdict(list)
MAX_HISTORY = 10

def get_properties():
    try:
        url = "https://inorental.canadacentral.cloudapp.azure.com/api/properties/"
        all_results = []
        while url:
            response = requests.get(url)
            logger.info(f"Properties API status: {response.status_code}")
            logger.info(f"Properties API response: {response.text[:500]}")
            data = response.json()
            all_results.extend(data.get("results", []))
            url = data.get("next")
        return all_results
    except Exception as e:
        logger.error(f"Error fetching properties: {str(e)}")
        return []

def format_property(property):
    # Defensive: If property is not a dict, try to parse it as JSON string
    if isinstance(property, str):
        import json
        try:
            property = json.loads(property)
        except Exception as e:
            logger.error(f"Could not parse property string: {property} ({e})")
            return ""
    # Defensive: If property is not a dict at this point, skip
    if not isinstance(property, dict):
        logger.error(f"Property is not a dict: {property}")
        return ""
    # Defensive: Use .get to avoid KeyError
    # If property is a Property instance, use get_property_type_display(), else fallback
    property_type_display = property.get_property_type_display() if hasattr(property, 'get_property_type_display') else property.get('property_type', '')
    return f'''
    {property.get('title', 'No Title')} (ID: {property.get('property_id', 'N/A')})
    {property.get('description', '')}
    {property.get('address_street', '')}, {property.get('address_city', '')}
    ${property.get('price_per_night', 'N/A')}/night
    {property_type_display} - {property.get('max_guests', '')} guests
    '''

def is_phone_number(text):
    pattern = r'\+?1?\s*\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}'
    return bool(re.search(pattern, text))

def get_gpt_response(user_message, properties, user_id):
    # Defensive: Ensure properties is a list of dicts
    formatted_properties = []
    for p in properties:
        try:
            formatted = format_property(p)
            if formatted.strip():
                formatted_properties.append(formatted)
        except Exception as e:
            logger.error(f"Error formatting property: {p} ({e})")
    properties_text = "\n".join(formatted_properties)
    history = conversation_history[user_id]
    
    messages = [
        {"role": "system", "content": """You are Max, a helpful real estate agent. Your main goals are:
1. First, understand what the user is looking for (budget, location, type of place).
2. Show them relevant properties.
3. When they show interest, share the property link: http://4.204.24.205/House/{property_id}

IMPORTANT: When sharing property links, always provide them in perfect state - no parentheses around them, no extra formatting, just the clean URL.

you may receive messages in french, in which case I expect you to reply in french. You may also receive messages in persian. I expect you to reply acccordingly.
try not to recommend rentals at first, get to know what they want first. do not get contact info from them.
Keep your responses brief, casual, and conversational. Use a friendly and approachable tone, and keep answers short and to the point.
"""}
    ]
    
    for msg in history:
        messages.append(msg)
    
    prompt = f'''Properties: {properties_text}
    User: {user_message}
    Focus on understanding their needs or getting their contact info.'''
    
    messages.append({"role": "user", "content": prompt})

    try:
        response = client.chat.completions.create(
            model="gpt-4.5-preview",
            messages=messages
        )
        
        conversation_history[user_id].append({"role": "user", "content": user_message})
        conversation_history[user_id].append({"role": "assistant", "content": response.choices[0].message.content})
        
        if len(conversation_history[user_id]) > MAX_HISTORY * 2:
            conversation_history[user_id] = conversation_history[user_id][-MAX_HISTORY*2:]
        
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"Error generating GPT response: {str(e)}")
        return "Sorry, having some tech issues. Try again in a sec?"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    conversation_history[user_id] = []
    await update.message.reply_text("Hey! 👋 I'm Max. What kind of place are you looking for? (Budget, location, etc.)")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_message = update.message.text
    
    if is_phone_number(user_message):
        phone_number = re.search(r'\+?1?\s*\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}', user_message).group()
        await update.message.reply_text("Perfect! I'll call you soon to chat about the properties.")
        return
    
    properties = get_properties()
    response = get_gpt_response(user_message, properties, user_id)
    await update.message.reply_text(response)

def main():
    try:
        application = Application.builder().token("7772253001:AAHpJdgFWkur6dr6EFIVvjbPO706doNHZ9s").build()
        application.add_handler(CommandHandler("start", start))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")
        raise

if __name__ == "__main__":
    while True:
        try:
            main()
        except Exception as e:
            logger.error(f"Bot crashed: {str(e)}")
            import time
            time.sleep(5)
            continue

# test 