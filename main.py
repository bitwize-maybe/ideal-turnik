import os
import re

from telegram.error import InvalidToken, TelegramError
from telegram.ext import Application, CommandHandler, MessageHandler, filters

from application import analyze
from telegram_adapter import make_document_handler, make_start_handler


def read_config() -> tuple[str, frozenset[int]]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Укажите корректный токен в TELEGRAM_BOT_TOKEN.")

    allowed_chats = os.environ.get("ALLOWED_CHAT_IDS", "").strip()
    if not allowed_chats:
        return token, frozenset()

    parts = allowed_chats.split(",")
    if not all(re.fullmatch(r"[+-]?[0-9]+", part.strip()) for part in parts):
        raise SystemExit("ALLOWED_CHAT_IDS: укажите целые идентификаторы чатов через запятую.")
    try:
        chat_ids = frozenset(int(part.strip()) for part in parts)
    except ValueError:
        raise SystemExit("ALLOWED_CHAT_IDS: неверный идентификатор чата.") from None
    return token, chat_ids


def main() -> None:
    token, chat_ids = read_config()
    proxy = os.environ.get("TELEGRAM_PROXY_URL", "").strip()
    try:
        builder = Application.builder().token(token)
        if proxy:
            try:
                builder.proxy(proxy).get_updates_proxy(proxy)
                app = builder.build()
            except (ValueError, ImportError):
                raise SystemExit("Проверьте TELEGRAM_PROXY_URL и установите зависимости из requirements.txt.") from None
        else:
            app = builder.build()
        app.add_handler(CommandHandler("start", make_start_handler(chat_ids)))
        app.add_handler(MessageHandler(filters.Document.ALL, make_document_handler(analyze, chat_ids)))
        app.run_polling(allowed_updates=["message"], bootstrap_retries=0)
    except InvalidToken:
        raise SystemExit("Telegram отклонил TELEGRAM_BOT_TOKEN. Проверьте токен.") from None
    except TelegramError:
        raise SystemExit("Не удалось запустить бота. Проверьте соединение с Telegram.") from None


if __name__ == "__main__":
    main()
