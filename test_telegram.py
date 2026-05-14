"""Quick test — sends a single test message to the Telegram channel."""
import asyncio
from telegram import Bot
from telegram.constants import ParseMode
import config

async def main():
    print(f"Connecting to Telegram...")
    print(f"Bot token: {config.TELEGRAM_BOT_TOKEN[:10]}...")
    print(f"Channel: {config.TELEGRAM_CHANNEL_ID}")

    async with Bot(token=config.TELEGRAM_BOT_TOKEN) as bot:
        me = await bot.get_me()
        print(f"Bot name: @{me.username}")

        msg = await bot.send_message(
            chat_id=config.TELEGRAM_CHANNEL_ID,
            text="*✅ בוט החדשות פעיל!*\n\nהמערכת מחוברת ועובדת כראוי.",
            parse_mode=ParseMode.MARKDOWN,
        )
        print(f"Message sent! ID: {msg.message_id}")

asyncio.run(main())
