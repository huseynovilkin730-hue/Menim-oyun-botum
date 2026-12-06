
import os
import random
import sqlite3
from collections import Counter

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DB = "casino.db"

def connect():
    return sqlite3.connect(DB)

def setup():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance INTEGER DEFAULT 1000
            )
        """)

def register(user):
    with connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)",
            (user.id, user.username or "Player")
        )
        db.execute(
            "UPDATE users SET username=? WHERE user_id=?",
            (user.username or "Player", user.id)
        )

def balance(user_id):
    with connect() as db:
        row = db.execute(
            "SELECT balance FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()
        return row[0] if row else 0

def change_balance(user_id, amount):
    with connect() as db:
        db.execute(
            "UPDATE users SET balance=balance+? WHERE user_id=?",
            (amount, user_id)
        )

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    register(user)

    await update.message.reply_text(
        "🎰 Xoş gəlmisən AZ CASINO-ya!\n\n"
        "🎁 Başlanğıc balansın: 1000 virtual kredit\n\n"
        "/balance - Balansın\n"
        "/slot 100 - Slot oyunu\n"
        "/roulette red 100 - Rulet\n"
        "/poker 100 - Poker\n"
        "/help - Kömək"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎮 AZ CASINO əmrləri:\n\n"
        "/start - Başla\n"
        "/balance - Balans\n"
        "/slot 100 - Slot\n"
        "/roulette red 100 - Qırmızı rulet\n"
        "/roulette black 100 - Qara rulet\n"
        "/poker 100 - Poker\n"
        "/admin - Admin paneli"
    )

async def show_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register(update.effective_user)
    amount = balance(update.effective_user.id)
    await update.message.reply_text(
        f"💰 Balansın: {amount} virtual kredit"
    )

def get_bet(context, index=0):
    try:
        bet = int(context.args[index])
        if bet <= 0 or bet > 100000:
            return None
        return bet
    except (ValueError, IndexError):
        return None

async def slot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    register(update.effective_user)
    bet = get_bet(context)

    if bet is None:
        await update.message.reply_text("İstifadə: /slot 100")
        return

    if balance(user_id) < bet:
        await update.message.reply_text("Kifayət qədər virtual kreditin yoxdur.")
        return

    change_balance(user_id, -bet)

    symbols = ["🍒", "🍋", "🍇", "⭐", "7️⃣"]
    result = [random.choice(symbols) for _ in range(3)]

    if result[0] == result[1] == result[2]:
        prize = bet * 5
    elif len(set(result)) == 2:
        prize = bet * 2
    else:
        prize = 0

    if prize:
        change_balance(user_id, prize)

    await update.message.reply_text(
        f"🎰 {' | '.join(result)}\n\n"
        f"Uduş: {prize} virtual kredit\n"
        f"Balans: {balance(user_id)}"
    )

async def roulette(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    register(update.effective_user)

    if len(context.args) != 2:
        await update.message.reply_text(
            "İstifadə: /roulette red 100\n"
            "və ya /roulette black 100"
        )
        return

    choice = context.args[0].lower()
    bet = get_bet(context, 1)

    if choice not in ("red", "black") or bet is None:
        await update.message.reply_text("Seçim red və ya black olmalıdır.")
        return

    if balance(user_id) < bet:
        await update.message.reply_text("Virtual kreditin kifayət etmir.")
        return

    change_balance(user_id, -bet)

    number = random.randint(0, 36)
    red_numbers = {
        1, 3, 5, 7, 9, 12, 14, 16, 18,
        19, 21, 23, 25, 27, 30, 32, 34, 36
    }

    color = (
        "green" if number == 0
        else "red" if number in red_numbers
        else "black"
    )

    prize = bet * 2 if choice == color else 0

    if prize:
        change_balance(user_id, prize)

    await update.message.reply_text(
        f"🎡 Nəticə: {number} ({color})\n"
        f"Uduş: {prize} virtual kredit\n"
        f"Balans: {balance(user_id)}"
    )

def poker_hand():
    suits = ["♠", "♥", "♦", "♣"]
    ranks = list(range(2, 15))
    deck = [(r, s) for r in ranks for s in suits]
    hand = random.sample(deck, 5)

    values = sorted([c[0] for c in hand])
    counts = sorted(Counter(values).values(), reverse=True)
    flush = len({c[1] for c in hand}) == 1

    straight = (
        len(set(values)) == 5
        and (
            values[-1] - values[0] == 4
            or values == [2, 3, 4, 5, 14]
        )
    )

    if straight and flush:
        rank, name = 8, "Straight flush"
    elif counts == [4, 1]:
        rank, name = 7, "Four of a kind"
    elif counts == [3, 2]:
        rank, name = 6, "Full house"
    elif flush:
        rank, name = 5, "Flush"
    elif straight:
        rank, name = 4, "Straight"
    elif counts == [3, 1, 1]:
        rank, name = 3, "Three of a kind"
    elif counts == [2, 2, 1]:
        rank, name = 2, "Two pair"
    elif counts == [2, 1, 1, 1]:
        rank, name = 1, "Pair"
    else:
        rank, name = 0, "High card"

    return hand, rank, name

async def poker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    register(update.effective_user)
    bet = get_bet(context)

    if bet is None:
        await update.message.reply_text("İstifadə: /poker 100")
        return

    if balance(user_id) < bet:
        await update.message.reply_text("Virtual kreditin kifayət etmir.")
        return

    change_balance(user_id, -bet)

    hand, rank, name = poker_hand()
    multipliers = {
        1: 1, 2: 2, 3: 3, 4: 5,
        5: 7, 6: 10, 7: 20, 8: 50
    }
    prize = bet * multipliers.get(rank, 0)

    if prize:
        change_balance(user_id, prize)

    cards = " ".join(
        f"{r if r <= 10 else {11:'J', 12:'Q', 13:'K', 14:'A'}[r]}{s}"
        for r, s in hand
    )

    await update.message.reply_text(
        f"🃏 Kartların: {cards}\n"
        f"Nəticə: {name}\n"
        f"Uduş: {prize} virtual kredit\n"
        f"Balans: {balance(user_id)}"
    )

async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or ADMIN_ID == 0:
        await update.message.reply_text("Bu bölmə yalnız admin üçündür.")
        return

    await update.message.reply_text(
        "👑 AZ CASINO ADMIN PANEL\n\n"
        "/addcoins USER_ID AMOUNT - Kredit ver\n"
        "/stats - İstifadəçi sayı"
    )

async def addcoins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or ADMIN_ID == 0:
        return

    try:
        target = int(context.args[0])
        amount = int(context.args[1])
        if amount <= 0 or amount > 1000000:
            raise ValueError
    except (ValueError, IndexError):
        await update.message.reply_text(
            "İstifadə: /addcoins USER_ID AMOUNT"
        )
        return

    with connect() as db:
        exists = db.execute(
            "SELECT user_id FROM users WHERE user_id=?",
            (target,)
        ).fetchone()

    if not exists:
        await update.message.reply_text("İstifadəçi tapılmadı.")
        return

    change_balance(target, amount)
    await update.message.reply_text(
        f"✅ {amount} virtual kredit əlavə edildi."
    )

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or ADMIN_ID == 0:
        return

    with connect() as db:
        count = db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

    await update.message.reply_text(
        f"👥 Ümumi istifadəçi sayı: {count}"
    )

def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN Render-də təyin edilməyib.")

    setup()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("balance", show_balance))
    app.add_handler(CommandHandler("slot", slot))
    app.add_handler(CommandHandler("roulette", roulette))
    app.add_handler(CommandHandler("poker", poker))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("addcoins", addcoins))
    app.add_handler(CommandHandler("stats", stats))

    print("AZ CASINO bot started!")
    app.run_polling()

if __name__ == "__main__":
    main()
