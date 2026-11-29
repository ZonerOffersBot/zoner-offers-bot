"""Privacy-safe contact verification for Zoner Offers.
Only verifies the Telegram user's own shared contact; no third-party account enumeration.
"""
import re
from telegram import KeyboardButton, ReplyKeyboardMarkup


def request_own_contact_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("📱 Share my own number", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Share your own Telegram contact",
    )


def verify_own_contact(message):
    sender = getattr(message, "from_user", None)
    contact = getattr(message, "contact", None)
    if not sender or not contact:
        return None, "Please use the Share my own number button."
    if not contact.user_id or int(contact.user_id) != int(sender.id):
        return None, "For privacy, only your own Telegram contact can be verified."
    digits = re.sub(r"\D", "", contact.phone_number or "")
    if len(digits) < 7 or len(digits) > 15:
        return None, "Telegram did not provide a valid phone number."
    return ("*" * max(0, len(digits) - 4)) + digits[-4:], None
