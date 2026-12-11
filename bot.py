import os
import sqlite3
import logging
from datetime import datetime, timezone

from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])
DB_PATH = os.getenv("DB_PATH", "bot_data.sqlite3")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            points INTEGER NOT NULL DEFAULT 0,
            referred_by INTEGER,
            created_at TEXT NOT NULL
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            group_id INTEGER,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        )""")


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔁 تبادل داوطلبانه", callback_data="exchange")],
        [InlineKeyboardButton("🔗 مشاهده لینک گروه‌ها", callback_data="links")],
        [InlineKeyboardButton("👥 لینک دعوت من", callback_data="referral")],
        [InlineKeyboardButton("⭐ امتیاز من", callback_data="points")],
        [InlineKeyboardButton("📝 درخواست تأیید عضویت", callback_data="verify")],
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    referrer = None
    if context.args:
        try:
            candidate = int(context.args[0])
            if candidate != user.id:
                referrer = candidate
        except ValueError:
            pass

    with db() as c:
        existing = c.execute(
            "SELECT user_id FROM users WHERE user_id=?", (user.id,)
        ).fetchone()
        if not existing:
            valid_referrer = None
            if referrer and c.execute(
                "SELECT user_id FROM users WHERE user_id=?", (referrer,)
            ).fetchone():
                valid_referrer = referrer
            c.execute(
                """INSERT INTO users(user_id, username, referred_by, created_at)
                   VALUES(?,?,?,?)""",
                (user.id, user.username, valid_referrer,
                 datetime.now(timezone.utc).isoformat())
            )
            if valid_referrer:
                c.execute(
                    "UPDATE users SET points=points+20 WHERE user_id=?",
                    (valid_referrer,)
                )
                try:
                    await context.bot.send_message(
                        valid_referrer,
                        "🎉 یک کاربر جدید با لینک دعوت شما وارد ربات شد؛ ۲۰ امتیاز گرفتید."
                    )
                except Exception:
                    pass
        else:
            c.execute("UPDATE users SET username=? WHERE user_id=?",
                      (user.username, user.id))

    await update.message.reply_text(
        "سلام! به ربات تبادل و معرفی داوطلبانه گروه‌ها خوش آمدی.\n"
        "عضویت در گروه‌ها اختیاری است. امتیاز دعوت فقط برای کاربران جدید و یکتا ثبت می‌شود.",
        reply_markup=main_keyboard()
    )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id

    if q.data == "exchange":
        await q.edit_message_text(
            "🔁 در بخش تبادل، گروه‌های معرفی‌شده را می‌بینی. "
            "فقط در گروه‌هایی عضو شو که واقعاً به آن‌ها علاقه داری.\n"
            "برای دیدن لینک‌ها «مشاهده لینک گروه‌ها» را بزن.",
            reply_markup=main_keyboard()
        )
    elif q.data == "links":
        with db() as c:
            groups = c.execute(
                "SELECT id,title,url FROM groups WHERE active=1 ORDER BY id DESC"
            ).fetchall()
        if not groups:
            await q.edit_message_text(
                "هنوز گروهی ثبت نشده است. مدیر می‌تواند با دستور /addgroup گروه اضافه کند.",
                reply_markup=main_keyboard()
            )
            return
        lines = ["🔗 گروه‌های معرفی‌شده (عضویت کاملاً داوطلبانه):"]
        for g in groups:
            lines.append(f"\n• {g['title']}\n{g['url']}")
        await q.edit_message_text("\n".join(lines), reply_markup=main_keyboard(),
                                  disable_web_page_preview=True)
    elif q.data == "referral":
        me = await context.bot.get_me()
        link = f"https://t.me/{me.username}?start={uid}"
        await q.edit_message_text(
            f"👥 لینک دعوت اختصاصی شما:\n{link}\n\n"
            "برای هر کاربر جدید و یکتایی که با این لینک وارد شود، ۲۰ امتیاز می‌گیرید.",
            reply_markup=main_keyboard(),
            disable_web_page_preview=True
        )
    elif q.data == "points":
        with db() as c:
            row = c.execute("SELECT points FROM users WHERE user_id=?", (uid,)).fetchone()
        points = row["points"] if row else 0
        await q.edit_message_text(f"⭐ امتیاز فعلی شما: {points}",
                                  reply_markup=main_keyboard())
    elif q.data == "verify":
        with db() as c:
            pending = c.execute(
                "SELECT id FROM requests WHERE user_id=? AND status='pending'",
                (uid,)
            ).fetchone()
            if pending:
                await q.edit_message_text(
                    "درخواست بررسی شما قبلاً ثبت شده و منتظر بررسی مدیر است.",
                    reply_markup=main_keyboard()
                )
                return
            cur = c.execute(
                "INSERT INTO requests(user_id,created_at) VALUES(?,?)",
                (uid, datetime.now(timezone.utc).isoformat())
            )
            request_id = cur.lastrowid

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("✅ تأیید و اعطای ۱۰ امتیاز",
                                 callback_data=f"approve:{request_id}"),
            InlineKeyboardButton("❌ رد درخواست",
                                 callback_data=f"reject:{request_id}")
        ]])
        await context.bot.send_message(
            ADMIN_ID,
            f"درخواست بررسی عضویت جدید\nکاربر: {uid}\nدرخواست: #{request_id}",
            reply_markup=keyboard
        )
        await q.edit_message_text(
            "✅ درخواستت برای مدیر ارسال شد. پس از بررسی دستی نتیجه اعلام می‌شود.",
            reply_markup=main_keyboard()
        )


async def admin_decision(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if q.from_user.id != ADMIN_ID:
        await q.answer("فقط مدیر اجازه این کار را دارد.", show_alert=True)
        return
    await q.answer()
    action, request_id = q.data.split(":")
    with db() as c:
        req = c.execute(
            "SELECT user_id,status FROM requests WHERE id=?", (int(request_id),)
        ).fetchone()
        if not req or req["status"] != "pending":
            await q.edit_message_text("این درخواست قبلاً بررسی شده یا وجود ندارد.")
            return
        status = "approved" if action == "approve" else "rejected"
        c.execute("UPDATE requests SET status=? WHERE id=?",
                  (status, int(request_id)))
        if action == "approve":
            c.execute("UPDATE users SET points=points+10 WHERE user_id=?",
                      (req["user_id"],))
    message = "درخواستت تأیید شد؛ ۱۰ امتیاز دریافت کردی. ⭐" if action == "approve" \
        else "درخواست عضویتت توسط مدیر تأیید نشد."
    await context.bot.send_message(req["user_id"], message)
    await q.edit_message_text(f"درخواست #{request_id} بررسی شد: {status}")


async def addgroup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    raw = update.message.text.partition(" ")[2]
    if "|" not in raw:
        await update.message.reply_text(
            "فرمت:\n/addgroup نام گروه | https://t.me/group_link"
        )
        return
    title, url = [x.strip() for x in raw.split("|", 1)]
    if not (url.startswith("https://t.me/") or url.startswith("https://telegram.me/")):
        await update.message.reply_text("لطفاً لینک معتبر تلگرام وارد کن.")
        return
    with db() as c:
        c.execute("INSERT INTO groups(title,url) VALUES(?,?)", (title, url))
    await update.message.reply_text("گروه با موفقیت ثبت شد. ✅")


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    with db() as c:
        users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        groups = c.execute("SELECT COUNT(*) n FROM groups WHERE active=1").fetchone()["n"]
        pending = c.execute(
            "SELECT COUNT(*) n FROM requests WHERE status='pending'"
        ).fetchone()["n"]
    await update.message.reply_text(
        f"📊 آمار ربات\nکاربران: {users}\nگروه‌های فعال: {groups}\n"
        f"درخواست‌های در انتظار: {pending}"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "دستورات:\n/start - شروع\n"
        "دستورات مدیر:\n/addgroup نام | لینک\n/stats"
    )


def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addgroup", addgroup))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CallbackQueryHandler(admin_decision, pattern=r"^(approve|reject):"))
    app.add_handler(CallbackQueryHandler(menu_callback))
    log.info("Bot is starting")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
