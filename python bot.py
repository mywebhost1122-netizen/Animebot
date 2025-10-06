import logging
import sqlite3
import json
import os

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    ConversationHandler,
)

# --- CONFIGURATION ---
BOT_TOKEN = "7906472286:AAGpLXb8S55dRoQv8TK4ZWsuKBJlhWpVuiE"
OWNER_ID = 6915982662
DATABASE_FILE = "anime_bot.db"

# --- LOGGING SETUP ---
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Conversation states
GET_ADMIN_ID = 0

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS animes (
            name TEXT PRIMARY KEY,
            file_id TEXT NOT NULL,
            file_type TEXT NOT NULL,
            caption TEXT,
            keyboard_markup TEXT
        )
    """)
    cursor.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)")
    cursor.execute("CREATE TABLE IF NOT EXISTS admins (user_id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()
    logger.info("Database initialized successfully.")

# --- HELPER FUNCTIONS ---
def is_admin(user_id: int) -> bool:
    if user_id == OWNER_ID:
        return True
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM admins WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

# --- COMMAND HANDLERS ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()
    welcome_message = """
┏━━━━━━━━━━━━━━━━━━━━━
✨ Welcome to Inflix Anime Provider Bot!  
‣🎬 Type the name of any Anime you love ❤️  
‣⚡ I’ll instantly find it for you — Fast, Easy & in HD!  
‣🍿 Explore Action, Romance, Fantasy & more!  
‣🔥 Stay tuned, Stay Otaku — Inflix got you covered!  
┗━━━━━━━━━━━━━━━━━━━━━
"""
    await update.message.reply_text(welcome_message)

async def add_anime_direct(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("This is an admin-only command.")
        return
    if not update.message.reply_to_message:
        await update.message.reply_text("Please reply to a message to save it.")
        return
    if not context.args:
        await update.message.reply_text("Please provide a name for the anime.\n\nUsage: /add <anime_name>")
        return
    message = update.message.reply_to_message
    anime_name = " ".join(context.args).strip().lower()
    file_id, file_type = (message.photo[-1].file_id, "photo") if message.photo else (message.video.file_id, "video") if message.video else (None, None)
    if not file_id:
        await update.message.reply_text("Error: You can only save posts with a photo or video.")
        return
    caption = message.caption
    keyboard_markup = json.dumps([[button.to_dict() for button in row] for row in message.reply_markup.inline_keyboard]) if message.reply_markup else None
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO animes (name, file_id, file_type, caption, keyboard_markup) VALUES (?, ?, ?, ?, ?)",
                       (anime_name, file_id, file_type, caption, keyboard_markup))
        conn.commit()
        await update.message.reply_text(f"✅ Anime '{anime_name}' saved successfully!")
    except sqlite3.IntegrityError:
        await update.message.reply_text("Error: An anime with this name already exists.")
    except Exception as e:
        logger.error(f"Error saving anime '{anime_name}': {e}")
        await update.message.reply_text(f"An error occurred: {e}")
    finally:
        conn.close()

async def delete_anime(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("This is an admin-only command.")
        return
    if not context.args:
        await update.message.reply_text("Please provide the name of the anime to delete.\n\nUsage: /del <anime_name>")
        return
    anime_name = " ".join(context.args).strip().lower()
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM animes WHERE name = ?", (anime_name,))
        if cursor.rowcount > 0:
            conn.commit()
            await update.message.reply_text(f"✅ Anime '{anime_name}' deleted successfully!")
        else:
            await update.message.reply_text(f"❓ Anime '{anime_name}' not found in the database.")
    except Exception as e:
        logger.error(f"Error deleting anime '{anime_name}': {e}")
        await update.message.reply_text(f"An error occurred: {e}")
    finally:
        conn.close()

async def total_animes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("This is an admin-only command.")
        return
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM animes ORDER BY name ASC")
        results = cursor.fetchall()
    except Exception as e:
        logger.error(f"Error fetching total animes: {e}")
        await update.message.reply_text("Database se data laate waqt ek error aa gaya.")
        return
    finally:
        if conn:
            conn.close()
    if not results:
        await update.message.reply_text("Database mein abhi tak koi anime save nahi hai.")
        return
    anime_names = [row[0] for row in results]
    count = len(anime_names)
    message = f"**Total Anime Count: {count}**\n\n__Anime List:__\n"
    for name in anime_names:
        message += f"- `{name.title()}`\n"
    await update.message.reply_text(message, parse_mode='Markdown')

async def add_admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if update.effective_user.id != OWNER_ID:
        await update.message.reply_text("This is an owner-only command.")
        return ConversationHandler.END
    await update.message.reply_text(
        "Kiya aap admin add karna chahte hain?\nToh mujhe uss admin ki User ID dein.\n\nProcess rokne ke liye /cancel bhejein."
    )
    return GET_ADMIN_ID

async def get_admin_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    try:
        admin_id = int(update.message.text)
    except ValueError:
        await update.message.reply_text("Yeh valid User ID nahi hai. Please sirf numeric ID bhejein.")
        return GET_ADMIN_ID
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (admin_id,))
        conn.commit()
        await update.message.reply_text(f"✅ Admin ID {admin_id} successfully add ho gaya hai!")
        logger.info(f"New admin {admin_id} was added by the owner.")
    except Exception as e:
        logger.error(f"Error adding admin {admin_id}: {e}")
        await update.message.reply_text(f"Admin add karte waqt ek error aa gaya: {e}")
    finally:
        conn.close()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Admin add karne ka process cancel kar diya gaya hai.")
    return ConversationHandler.END

# --- ANIME SEARCH ---
async def anime_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    search_term = update.message.text.strip().lower()
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM animes WHERE name = ?", (search_term,))
    result = cursor.fetchone()
    conn.close()
    if result:
        reply_markup = None
        if result['keyboard_markup']:
            try:
                keyboard_data = json.loads(result['keyboard_markup'])
                # === YAHAN PAR Galti THEEK KI GAYI HAI ===
                keyboard = [[InlineKeyboardButton(text=button_data['text'], url=button_data.get('url')) for button_data in row_data] for row_data in keyboard_data]
                reply_markup = InlineKeyboardMarkup(keyboard)
            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"Error parsing keyboard markup for '{search_term}': {e}")
        try:
            if result['file_type'] == 'photo':
                await context.bot.send_photo(chat_id=update.effective_chat.id, photo=result['file_id'], caption=result['caption'], reply_markup=reply_markup)
            elif result['file_type'] == 'video':
                await context.bot.send_video(chat_id=update.effective_chat.id, video=result['file_id'], caption=result['caption'], reply_markup=reply_markup)
        except Exception as e:
            await update.message.reply_text("Sorry, an error occurred while sending the anime.")
            logger.error(f"Error sending reconstructed message for '{search_term}': {e}")
    else:
        await update.message.reply_text("Sorry, this anime was not found.")

# --- MAIN FUNCTION ---
def main() -> None:
    init_db()
    
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .http_version("1.1")
        .get_updates_http_version("1.1")
        .build()
    )

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("addadmin", add_admin_start)],
        states={GET_ADMIN_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_admin_id)],},
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    application.add_handler(conv_handler)

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("add", add_anime_direct))
    application.add_handler(CommandHandler("del", delete_anime))
    application.add_handler(CommandHandler("totalanime", total_animes))
    
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, anime_search))

    print("Bot is running with error fix and robust network settings...")
    application.run_polling()

if __name__ == "__main__":
    main()