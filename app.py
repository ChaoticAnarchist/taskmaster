from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from config import BOT_TOKEN
from parser import parse_message
from task_manager import handle_action
from recurring import generate_recurring_tasks_for_today


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle the /start command"""
    await update.message.reply_text(
        "👋 Hey! I'm your Task Bot.\n\n"
        "Here's what I can do:\n"
        "• Add tasks — \"add buy groceries tomorrow\"\n"
        "• Add recurring tasks — \"add workout every monday and wednesday\"\n"
        "• List tasks — \"show today's tasks\" or \"what's due this week\"\n"
        "• Complete tasks — \"done 3\"\n"
        "• Delete tasks — \"delete 5\"\n\n"
        "Categories: personal (default), work, flat\n"
        "Just talk to me naturally! 🚀"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Process any text message through LLM parser and execute action"""
    user_message = update.message.text

    # Generate any recurring tasks for today
    generate_recurring_tasks_for_today()

    # Parse the message using Gemini
    parsed = parse_message(user_message)

    # Execute the action and get reply
    reply = handle_action(parsed)

    await update.message.reply_text(reply)


def main():
    """Start the bot"""
    # Initialize recurring tasks on startup
    generate_recurring_tasks_for_today()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    # Register handlers
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("🤖 Task Bot is running... Press Ctrl+C to stop.")
    app.run_polling()


if __name__ == "__main__":
    main()
