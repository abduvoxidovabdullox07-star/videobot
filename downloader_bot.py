import os
import asyncio
import subprocess
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

BOT_TOKEN = os.environ.get("BOT_TOKEN", "8322329687:AAEx3hVWW5GqAiWHIfAVvFsHH7n_c8DkYyM")

# Foydalanuvchining so'rovlarini saqlash
user_requests = {}

def is_valid_url(text):
    return "youtube.com" in text or "youtu.be" in text or "instagram.com" in text

def get_platform(url):
    if "instagram.com" in url:
        return "Instagram"
    elif "youtube.com" in url or "youtu.be" in url:
        return "YouTube"
    return "Noma'lum"

# ============ /start ============
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Salom!\n\n"
        "🎬 Men video yuklab beruvchi botman!\n\n"
        "📌 Foydalanish:\n"
        "YouTube yoki Instagram havolasini yuboring\n\n"
        "✅ Qo'llab-quvvatlayman:\n"
        "• YouTube videolar\n"
        "• Instagram Reels/Post videolar\n\n"
        "Havolani yuboring! 👇"
    )

# ============ SIFAT TANLASH ============
def quality_keyboard(url):
    buttons = [
        [
            InlineKeyboardButton("🔹 360p", callback_data=f"dl|360|{url}"),
            InlineKeyboardButton("🔸 720p", callback_data=f"dl|720|{url}"),
        ],
        [
            InlineKeyboardButton("💎 1080p", callback_data=f"dl|1080|{url}"),
            InlineKeyboardButton("🎵 Faqat audio", callback_data=f"dl|audio|{url}"),
        ],
    ]
    return InlineKeyboardMarkup(buttons)

# ============ HAVOLA QABUL QILISH ============
async def handle_url(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    
    if not is_valid_url(url):
        await update.message.reply_text(
            "❌ Noto'g'ri havola!\n\n"
            "YouTube yoki Instagram havolasini yuboring."
        )
        return

    platform = get_platform(url)
    await update.message.reply_text(
        f"✅ {platform} havolasi qabul qilindi!\n\n"
        "🎬 Qaysi sifatda yuklab olasiz?",
        reply_markup=quality_keyboard(url)
    )

# ============ YUKLAB OLISH ============
async def download_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data.split("|", 2)
    if len(data) < 3:
        return

    _, quality, url = data
    chat_id = query.message.chat_id

    await query.edit_message_text("⏳ Yuklanmoqda... Biroz kuting!")

    try:
        output_path = f"/tmp/{chat_id}_{quality}"

        if quality == "audio":
            # Faqat audio
            cmd = [
                "yt-dlp",
                "-x", "--audio-format", "mp3",
                "--audio-quality", "0",
                "-o", f"{output_path}.%(ext)s",
                "--no-playlist",
                url
            ]
        else:
            # Video
            height = quality.replace("p", "")
            cmd = [
                "yt-dlp",
                "-f", f"bestvideo[height<={height}]+bestaudio/best[height<={height}]",
                "--merge-output-format", "mp4",
                "-o", f"{output_path}.%(ext)s",
                "--no-playlist",
                url
            ]

        # Yuklab olish
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

        # Fayl topish
        import glob
        files = glob.glob(f"{output_path}.*")

        if not files:
            await context.bot.send_message(chat_id, "❌ Yuklab bo'lmadi. Havola noto'g'ri yoki cheklangan.")
            return

        file_path = files[0]
        file_size = os.path.getsize(file_path) / (1024 * 1024)  # MB

        if file_size > 50:
            await context.bot.send_message(
                chat_id,
                f"❌ Fayl juda katta ({file_size:.1f} MB)!\n"
                "Telegram 50 MB dan katta fayllarni yuborish imkoni yo'q.\n"
                "Kichikroq sifat tanlang."
            )
            os.remove(file_path)
            return

        # Yuborish
        if quality == "audio":
            await context.bot.send_message(chat_id, "✅ Musiqa tayyor! Yuklanmoqda... 🎵")
            with open(file_path, "rb") as f:
                await context.bot.send_audio(
                    chat_id,
                    audio=f,
                    caption="🎵 @sizning_bot orqali yuklandi"
                )
        else:
            await context.bot.send_message(chat_id, "✅ Video tayyor! Yuklanmoqda... 🎬")
            with open(file_path, "rb") as f:
                await context.bot.send_video(
                    chat_id,
                    video=f,
                    caption=f"🎬 {quality} sifat\n\n📥 @sizning_bot orqali yuklandi",
                    supports_streaming=True
                )

            # Video yuborilgandan keyin musiqa taklifi
            music_keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("🎵 Ha, musiqani ham ber!", callback_data=f"dl|audio|{url}"),
                    InlineKeyboardButton("❌ Kerak emas", callback_data="dismiss")
                ]
            ])
            await context.bot.send_message(
                chat_id,
                "🎵 Videodagi musiqani ham yuklash kerakmi?",
                reply_markup=music_keyboard
            )

        os.remove(file_path)

    except subprocess.TimeoutExpired:
        await context.bot.send_message(chat_id, "❌ Vaqt tugadi. Qayta urinib ko'ring.")
    except Exception as e:
        await context.bot.send_message(chat_id, f"❌ Xatolik yuz berdi: {str(e)[:100]}")

# ============ DISMISS ============
async def dismiss_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("👍 Yaxshi! Yangi havola yuboring.")

# ============ ISHGA TUSHIRISH ============
def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(download_callback, pattern="^dl\\|"))
    app.add_handler(CallbackQueryHandler(dismiss_callback, pattern="^dismiss$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_url))
    print("✅ Downloader bot ishga tushdi!")
    app.run_polling()

if __name__ == "__main__":
    main()
