# bot.py
import os
import json
import random
from typing import Dict, Any, List
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ===== CONFIG =====
TOKEN = "8059414156:AAHFuQE0QnGuP9KPJ3k0P1IhvkesdMG0K4U"       
MANAGER_ID = 787486374        
CAFE_PHONE_NUMBER = "+7 999 123 45 67"
ORDERS_FILE = "orders.json"        # persisted history (delivered/cancelled)

# ===== MENU ITEMS =====
MENU_ITEMS = {
    "Main Dishes": [
        {"name": "🍕 Pizza", "price": 500},
        {"name": "🍔 Burger", "price": 400},
        {"name": "🌭 Hotdog", "price": 350},
    ],
    "Drinks": [
        {"name": "🥤 Cola", "price": 100},
        {"name": "☕ Coffee", "price": 150},
        {"name": "🧃 Juice", "price": 120},
    ],
    "Desserts": [
        {"name": "🍰 Cake", "price": 300},
        {"name": "🍩 Donut", "price": 120},
        {"name": "🍨 Ice Cream", "price": 200},
    ]
}

# ===== IN-MEM STORAGE =====
# Active user carts and orders (not yet moved to history)
# user_orders[user_id] = {
#   "cart": [item dicts],
#   "order_number": "ORD1234",
#   "phone": str or None,
#   "address": str or None,
#   "status": "draft"|"pending"|"confirmed"|"out_for_delivery"|"delivered"|"cancelled",
#   "payment": None|"prepaid"|"cod"
# }
user_orders: Dict[int, Dict[str, Any]] = {}

# ===== JSON PERSISTENCE (history of orders that are delivered/cancelled) =====
def load_orders() -> List[Dict[str, Any]]:
    if os.path.exists(ORDERS_FILE):
        with open(ORDERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_orders(orders: List[Dict[str, Any]]):
    with open(ORDERS_FILE, "w", encoding="utf-8") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2)

def add_order_to_history(order: Dict[str, Any]):
    orders = load_orders()
    orders.append(order)
    save_orders(orders)

# ===== HELPERS =====
def gen_order_number() -> str:
    return f"ORD{random.randint(10000, 99999)}"

def build_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = []
    for category, items in MENU_ITEMS.items():
        # header (non-actionable)
        keyboard.append([InlineKeyboardButton(f"🟢 {category}", callback_data="header")])
        row = []
        for idx, item in enumerate(items, 1):
            btn = InlineKeyboardButton(f"{item['name']} - {item['price']}₽", callback_data=f"add|{item['name']}")
            row.append(btn)
            if idx % 2 == 0:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)
    # quick actions row
    keyboard.append([InlineKeyboardButton("🛒 View Cart", callback_data="view_cart"),
                     InlineKeyboardButton("🛒 Checkout", callback_data="checkout")])
    keyboard.append([InlineKeyboardButton("📦 My Orders", callback_data="myorders_btn"),
                     InlineKeyboardButton("📞 Contact", callback_data="contact")])
    keyboard.append([InlineKeyboardButton("🕒 Hours", callback_data="hours")])
    return InlineKeyboardMarkup(keyboard)

def build_cart_keyboard(user_id: int) -> InlineKeyboardMarkup:
    order = user_orders.get(user_id)
    buttons = []
    if not order:
        return build_menu_keyboard()
    # Remove item buttons (with index)
    for idx, item in enumerate(order["cart"]):
        buttons.append([InlineKeyboardButton(f"❌ Remove {item['name']}", callback_data=f"remove|{idx}")])
    # checkout / cancel
    buttons.append([InlineKeyboardButton("🛒 Checkout", callback_data="checkout"),
                    InlineKeyboardButton("⬅ Menu", callback_data="back_menu")])
    buttons.append([InlineKeyboardButton("❌ Cancel Entire Order", callback_data="cancel_self")])
    return InlineKeyboardMarkup(buttons)

def build_manager_order_keyboard(user_id: int) -> InlineKeyboardMarkup:
    # Buttons operate on the user's order (use user id encoded)
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Confirm", callback_data=f"mgr_confirm|{user_id}"),
         InlineKeyboardButton("❌ Cancel", callback_data=f"mgr_cancel|{user_id}")],
        [InlineKeyboardButton("🚚 Out for Delivery", callback_data=f"mgr_delivery|{user_id}"),
         InlineKeyboardButton("📦 Delivered", callback_data=f"mgr_delivered|{user_id}")]
    ])

def order_summary_text(order: Dict[str, Any], include_customer=True) -> str:
    items = order.get("cart", [])
    items_text = "\n".join([f"- {i['name']} — {i['price']}₽" for i in items]) or "(no items)"
    total = sum(i['price'] for i in items)
    lines = []
    lines.append(f"Order #: {order.get('order_number')}")
    if include_customer:
        lines.append(f"Customer: {order.get('customer', '—')}")
        lines.append(f"Phone: {order.get('phone', '—')}")
        lines.append(f"Address: {order.get('address', '—')}")
    lines.append("Items:")
    lines.append(items_text)
    lines.append(f"Total: {total}₽")
    lines.append(f"Payment: {order.get('payment', '—')}")
    lines.append(f"Status: {order.get('status', '—')}")
    return "\n".join(lines)

# ===== COMMANDS =====
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        "👋 Welcome to Demo Café!\nUse /menu to browse, /myorders to view your orders, /contact or press the buttons below.",
        reply_markup=build_menu_keyboard()
    )
    # If manager, show a quick hint
    if user.id == MANAGER_ID:
        await context.bot.send_message(chat_id=MANAGER_ID, text="👨‍💼 Manager: use /orders to view orders")

async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📜 Menu:", reply_markup=build_menu_keyboard())

async def cmd_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = f"📞 Contact Us\nPhone: {CAFE_PHONE_NUMBER}\nAddress: Москва, Арбат 12\nEmail: support@democafe.ru"
    await update.message.reply_text(text)

async def cmd_hours(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = "🕒 Opening Hours\nMon-Fri: 09:00 — 22:00\nSat-Sun: 10:00 — 23:00"
    await update.message.reply_text(text)

# ===== USER ORDERS DASHBOARD (command) =====
async def cmd_myorders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    # Active order
    order = user_orders.get(user_id)
    if not order:
        # show past & history
        history = load_orders()
        user_history = [o for o in history if o.get("user_id") == user_id]
        if not user_history:
            await update.message.reply_text("📦 No orders found. Start with /menu")
            return
        # send separate messages for each historic order
        for o in user_history:
            await update.message.reply_text(order_summary_text(o))
        return
    # show active order summary with possible cancellation
    text = order_summary_text(order)
    keyboard = []
    if order.get("status") in ("draft", "pending"):
        keyboard.append([InlineKeyboardButton("❌ Cancel Order", callback_data="cancel_self")])
    keyboard.append([InlineKeyboardButton("⬅ Back to Menu", callback_data="back_menu")])
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

# ===== MANAGER DASHBOARD (/orders) – sends separate messages per order =====
async def cmd_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != MANAGER_ID:
        await update.message.reply_text("❌ This command is only for the manager.")
        return

    # active orders (user_orders)
    if not user_orders and not load_orders():
        await update.message.reply_text("📋 No orders yet.")
        return

    # First send active orders
    for uid, order in list(user_orders.items()):
        # include customer info
        await context.bot.send_message(
            chat_id=MANAGER_ID,
            text=f"📩 Active Order\n{order_summary_text(order)}",
            reply_markup=build_manager_order_keyboard(uid)
        )

    # Then send historical orders (delivered/cancelled)
    history = load_orders()
    if history:
        for o in history:
            await context.bot.send_message(
                chat_id=MANAGER_ID,
                text=f"🗄 Past Order\n{o.get('order_number')} — {o.get('status')}\n{o.get('customer')}\nTotal: {sum(i['price'] for i in o.get('cart', []))}₽"
            )

# ===== CALLBACK QUERY HANDLER (main routing for callback_data) =====
async def callback_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    # menu header / back to menu
    if data == "header":
        return
    if data == "back_menu":
        await query.edit_message_text("📜 Menu:", reply_markup=build_menu_keyboard())
        return
    if data == "myorders_btn":
        # show user orders using same logic as /myorders
        order = user_orders.get(user_id)
        if not order:
            history = load_orders()
            user_history = [o for o in history if o.get("user_id") == user_id]
            if not user_history:
                await query.edit_message_text("📦 No orders found. Start with /menu", reply_markup=build_menu_keyboard())
                return
            for o in user_history:
                await query.message.reply_text(order_summary_text(o))
            return
        text = order_summary_text(order)
        keyboard = []
        if order.get("status") in ("draft", "pending"):
            keyboard.append([InlineKeyboardButton("❌ Cancel Order", callback_data="cancel_self")])
        keyboard.append([InlineKeyboardButton("⬅ Back to Menu", callback_data="back_menu")])
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        return
    if data == "contact":
        await query.edit_message_text(f"📞 Contact Us\nPhone: {CAFE_PHONE_NUMBER}\nAddress: Москва, Арбат 12\nEmail: support@democafe.ru")
        return
    if data == "hours":
        await query.edit_message_text("🕒 Opening Hours\nMon-Fri: 09:00 — 22:00\nSat-Sun: 10:00 — 23:00")
        return

    # ADD ITEM to cart
    if data.startswith("add|"):
        item_name = data.split("|", 1)[1]
        item = next((i for c in MENU_ITEMS.values() for i in c if i["name"] == item_name), None)
        if not item:
            await query.edit_message_text("❌ Item not found.", reply_markup=build_menu_keyboard())
            return
        if user_id not in user_orders:
            user_orders[user_id] = {
                "cart": [],
                "order_number": gen_order_number(),
                "phone": None,
                "address": None,
                "status": "draft",
                "payment": None,
                "user_id": user_id,
                "customer": None
            }
        user_orders[user_id]["cart"].append(item)
        await query.edit_message_text(f"✅ Added {item_name}.", reply_markup=build_menu_keyboard())
        return

    # VIEW CART
    if data == "view_cart":
        order = user_orders.get(user_id)
        if not order or not order["cart"]:
            await query.edit_message_text("🛒 Your cart is empty.", reply_markup=build_menu_keyboard())
            return
        items_text = "\n".join([f"{idx+1}. {i['name']} — {i['price']}₽" for idx, i in enumerate(order["cart"])])
        total = sum(i['price'] for i in order["cart"])
        await query.edit_message_text(
            f"🛒 Cart:\n{items_text}\n\nTotal: {total}₽",
            reply_markup=build_cart_keyboard(user_id)
        )
        return

    # REMOVE ITEM (by index)
    if data.startswith("remove|"):
        idx = int(data.split("|", 1)[1])
        order = user_orders.get(user_id)
        if not order or idx < 0 or idx >= len(order["cart"]):
            await query.edit_message_text("❌ Invalid item.", reply_markup=build_menu_keyboard())
            return
        removed = order["cart"].pop(idx)
        # After removal, show cart again (user stays in cart)
        if not order["cart"]:
            await query.edit_message_text("🛒 Your cart is empty.", reply_markup=build_menu_keyboard())
            return
        items_text = "\n".join([f"{i+1}. {it['name']} — {it['price']}₽" for i, it in enumerate(order["cart"])])
        total = sum(i['price'] for i in order["cart"])
        await query.edit_message_text(f"🛒 Item removed: {removed['name']}\n\nCart:\n{items_text}\nTotal: {total}₽",
                                      reply_markup=build_cart_keyboard(user_id))
        return

    # CANCEL ENTIRE ORDER (user)
    if data == "cancel_self":
        if user_id in user_orders:
            order = user_orders[user_id]
            order["status"] = "cancelled"
            order["customer"] = query.from_user.full_name
            add_order_to_history(order.copy())
            user_orders.pop(user_id, None)
            await query.edit_message_text("❌ Your order has been cancelled. You can start a new one with /menu")
            return
        await query.edit_message_text("❌ No active order to cancel.", reply_markup=build_menu_keyboard())
        return

    # CHECKOUT -> ask phone
    if data == "checkout":
        order = user_orders.get(user_id)
        if not order or not order["cart"]:
            await query.edit_message_text("❌ Your cart is empty.", reply_markup=build_menu_keyboard())
            return
        # ask phone
        await query.edit_message_text("📱 Please enter your phone number (e.g. +7XXXXXXXXXX):")
        context.user_data["awaiting_phone"] = True
        return

    # PAYMENT HANDLER for manager side actions (mgr_*), manager only
    if data.startswith("mgr_"):
        # manager actions encoded: mgr_confirm|uid etc
        action, uid_s = data.split("|", 1)
        uid = int(uid_s)
        if query.from_user.id != MANAGER_ID:
            await query.edit_message_text("❌ Only manager can do this.")
            return
        order = user_orders.get(uid)
        if not order:
            await query.edit_message_text("❌ Order not found (maybe already completed).")
            return

        if action == "mgr_confirm":
            order["status"] = "confirmed"
            await context.bot.send_message(uid, f"✅ Your order {order['order_number']} has been confirmed by the manager.")
            # update manager message but keep buttons
            await query.edit_message_text(f"☑ Confirmed\n{order_summary_text(order)}", reply_markup=build_manager_order_keyboard(uid))
            return

        if action == "mgr_cancel":
            order["status"] = "cancelled"
            add_order_to_history(order.copy())
            await context.bot.send_message(uid, f"❌ Your order {order['order_number']} was cancelled by manager.")
            user_orders.pop(uid, None)
            await query.edit_message_text(f"🚫 Cancelled\nOrder {order['order_number']} cancelled.", reply_markup=build_manager_order_keyboard(uid))
            return

        if action == "mgr_delivery":
            order["status"] = "out_for_delivery"
            await context.bot.send_message(uid, f"🚚 Your order {order['order_number']} is out for delivery!")
            await query.edit_message_text(f"🚚 Out for delivery\n{order_summary_text(order)}", reply_markup=build_manager_order_keyboard(uid))
            return

        if action == "mgr_delivered":
            order["status"] = "delivered"
            add_order_to_history(order.copy())
            await context.bot.send_message(uid, f"✅ Your order {order['order_number']} has been delivered. Enjoy!")
            user_orders.pop(uid, None)
            await query.edit_message_text(f"✅ Delivered\nOrder {order['order_number']} marked delivered.", reply_markup=build_manager_order_keyboard(uid))
            return

    # PREPAID / COD selection by user after phone+address step -> data == "pay_prepaid" or "pay_cod"
    if data in ("pay_prepaid", "pay_cod"):
        order = user_orders.get(user_id)
        if not order:
            await query.edit_message_text("❌ No active order.")
            return
        items_text = "\n".join([f"{i['name']} — {i['price']}₽" for i in order["cart"]])
        total = sum(i['price'] for i in order["cart"])
        if data == "pay_prepaid":
            order["payment"] = "prepaid"
            order["status"] = "pending"
            # ask user to pay to cafe number and send screenshot
            await query.edit_message_text(
                f"💳 Please pay {total}₽ to the cafe number:\n📱 {CAFE_PHONE_NUMBER}\n\n"
                "After payment, send a screenshot here in chat. We'll notify manager once we receive it.\n"
                f"Order #: {order['order_number']}"
            )
            return
        else:  # COD
            order["payment"] = "cod"
            order["status"] = "pending"
            order["customer"] = query.from_user.full_name
            # send order to manager (COD)
            await context.bot.send_message(
                chat_id=MANAGER_ID,
                text=f"📩 New COD Order\n{order_summary_text(order)}",
                reply_markup=build_manager_order_keyboard(user_id)
            )
            await query.edit_message_text("⏳ Your order has been sent to the manager. Wait for confirmation.")
            return

    # fallback
    await query.edit_message_text("Unknown action. Use /menu to start.", reply_markup=build_menu_keyboard())

# ===== TEXT MESSAGE HANDLER (phone, address, free text) =====
async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    text = update.message.text.strip()

    # awaiting phone?
    if context.user_data.get("awaiting_phone"):
        if user_id not in user_orders or not user_orders[user_id]["cart"]:
            context.user_data["awaiting_phone"] = False
            await update.message.reply_text("❌ No active cart. Use /menu to start.")
            return
        user_orders[user_id]["phone"] = text
        context.user_data["awaiting_phone"] = False
        context.user_data["awaiting_address"] = True
        await update.message.reply_text("📍 Now enter your delivery address:")
        return

    # awaiting address?
    if context.user_data.get("awaiting_address"):
        if user_id not in user_orders:
            context.user_data["awaiting_address"] = False
            await update.message.reply_text("❌ No active cart. Use /menu to start.")
            return
        user_orders[user_id]["address"] = text
        context.user_data["awaiting_address"] = False
        order = user_orders[user_id]
        order["customer"] = update.message.from_user.full_name
        order["status"] = "draft"  # will become pending after payment selection
        # show summary and ask prepaid or cod
        items_text = "\n".join([f"{i['name']} — {i['price']}₽" for i in order["cart"]])
        total = sum(i['price'] for i in order["cart"])
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("💳 Prepaid", callback_data="pay_prepaid"),
             InlineKeyboardButton("💵 Cash on Delivery", callback_data="pay_cod")],
            [InlineKeyboardButton("❌ Cancel Order", callback_data="cancel_self")]
        ])
        await update.message.reply_text(
            f"🧾 Order Summary\nOrder #: {order['order_number']}\n{items_text}\nTotal: {total}₽\n\n"
            "Choose payment method:",
            reply_markup=keyboard
        )
        return

    # not awaiting anything: friendly reply
    await update.message.reply_text("I didn't understand. Use /menu to browse our menu, /myorders to view orders.")

# ===== PHOTO HANDLER (for payment screenshots) =====
async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if user_id not in user_orders:
        await update.message.reply_text("❌ You have no active order.")
        return
    order = user_orders[user_id]
    if order.get("payment") != "prepaid":
        await update.message.reply_text("❌ This order is not set to Prepaid. Use /menu to start a new order.")
        return
    # forward screenshot to manager with order details and manager keyboard
    photo_file_id = update.message.photo[-1].file_id
    await context.bot.send_photo(
        chat_id=MANAGER_ID,
        photo=photo_file_id,
        caption=f"📩 Prepaid Payment Received\n{order_summary_text(order)}",
        reply_markup=build_manager_order_keyboard(user_id)
    )
    await update.message.reply_text("✅ Screenshot received. Waiting for manager confirmation.")
    # keep order in active storage for manager to confirm/deliver/cancel

# ===== BOOT & HANDLERS =====
def main():
    app = Application.builder().token(TOKEN).build()

    # commands
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("contact", cmd_contact))
    app.add_handler(CommandHandler("hours", cmd_hours))
    app.add_handler(CommandHandler("myorders", cmd_myorders))
    app.add_handler(CommandHandler("orders", cmd_orders))  # manager only

    # callbacks & messages
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_handler(MessageHandler(filters.PHOTO, photo_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
