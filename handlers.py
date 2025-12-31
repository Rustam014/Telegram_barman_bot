from aiogram import Router, types
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram import F
from pathlib import Path

from storage import (
    get_all_cocktails,
    get_cocktail_by_id,
    add_order,
    delete_order,
    get_orders,
    set_cocktail_availability,
)
from config import BARMAN_IDS

router = Router()
user_menu_messages: dict[int, list[int]] = {}

@router.message(Command("all_commands", ignore_mention=True))
async def all_commands_cmd(msg: types.Message):
    if msg.from_user.id not in BARMAN_IDS:
        return

    await msg.answer(
        "🛠 <b>Все команды</b>\n\n"
        "/start\n"
        "/help\n"
        "/menu\n"
        "/menu_images\n"
        "/order <id>\n\n"
        "— админ —\n"
        "/show_orders\n"
        "/delete <id>\n"
        "/restore <id>\n"
        "/all_commands"
    )

@router.message(CommandStart())
async def start_cmd(msg: types.Message):
    await msg.answer(
        "🍸 Привет!\n\n"
        "Я бот для заказа коктейлей.\n"
        "Посмотреть меню: /menu\n"
        "Посмотреть команды: /help"
    )

@router.message(Command("help", ignore_mention=True))
async def help_cmd(msg: types.Message):
    await msg.answer(
        "📖 <b>Доступные команды</b>\n\n"
        "/start\n"
        "/menu — меню коктейлей\n"
        "/menu_images — меню с картинками\n"
        "/order <id> — заказать коктейль\n"
        "/donate — поддержать проект ❤️",
    )


@router.message(Command("menu"))
async def menu_cmd(msg: types.Message):
    # удаляем старые меню (и text, и images)
    await clear_old_menu(msg.bot, msg.chat.id)

    cocktails = get_all_cocktails()

    if not cocktails:
        sent = await msg.answer("Меню пусто.")
        user_menu_messages[msg.chat.id] = [sent.message_id]
        return

    lines = ["🍸 <b>Меню коктейлей</b>\n"]
    keyboard = []

    for c in cocktails:
        status = "✅ доступен" if c["available"] else "❌ недоступен"
        lines.append(f"{c['id']}. {c['name']} — {status}")

        if c["available"]:
            keyboard.append([
                InlineKeyboardButton(
                    text=f"🍸 Заказать {c['name']}",
                    callback_data=f"order:{c['id']}"
                )
            ])

    markup = InlineKeyboardMarkup(inline_keyboard=keyboard) if keyboard else None

    sent = await msg.answer(
        "\n".join(lines),
        reply_markup=markup,
        parse_mode="HTML"
    )

    # сохраняем id сообщения меню для последующего автоудаления
    user_menu_messages[msg.chat.id] = [sent.message_id]



async def clear_old_menu(bot, chat_id: int):
    ids = user_menu_messages.get(chat_id, [])

    for msg_id in ids:
        try:
            await bot.delete_message(chat_id, msg_id)
        except:
            pass

    user_menu_messages[chat_id] = []


@router.message(Command("menu_images"))
async def menu_images_cmd(msg: types.Message):
    await clear_old_menu(msg.bot, msg.chat.id)

    cocktails = get_all_cocktails()

    if not cocktails:
        await msg.answer("Меню пусто.")
        return

    user_menu_messages[msg.chat.id] = []

    for c in cocktails:
        image_path = Path("assets/cocktails") / c["image"]

        caption_lines = [
            f"🍸 <b>{c['name']}</b>",
        ]

        keyboard = None

        if not c["available"]:
            caption_lines.append("⛔ <i>Временно недоступен</i>")
        else:
            keyboard = order_image_keyboard(c["id"])

        caption = "\n".join(caption_lines)

        if image_path.exists():
            sent = await msg.bot.send_photo(
                chat_id=msg.chat.id,
                photo=FSInputFile(image_path),
                caption=caption,
                reply_markup=keyboard,
                parse_mode="HTML"
            )
        else:
            sent = await msg.answer(
                caption + "\n\n⚠️ Изображение не найдено",
                reply_markup=keyboard,
                parse_mode="HTML"
            )

        user_menu_messages[msg.chat.id].append(sent.message_id)


@router.callback_query(F.data.startswith("order:"))
async def order_inline_cb(cb: types.CallbackQuery):
    cocktail_id = int(cb.data.split(":")[1])
    cocktail = get_cocktail_by_id(cocktail_id)

    if not cocktail or not cocktail["available"]:
        await cb.answer("Этот коктейль недоступен", show_alert=True)
        return

    await cb.message.answer(
        f"🍸 <b>{cocktail['name']}</b>\n"
        "Подтвердить заказ?",
        reply_markup=confirm_keyboard(cocktail_id),
        parse_mode="HTML"
    )

    await cb.answer()


@router.callback_query(F.data.startswith("confirm_order:"))
async def confirm_order_cb(cb: types.CallbackQuery):
    cocktail_id = int(cb.data.split(":")[1])
    user = cb.from_user

    cocktail = get_cocktail_by_id(cocktail_id)

    if not cocktail or not cocktail["available"]:
        await cb.answer("Коктейль недоступен", show_alert=True)
        return

    # удаляем сообщение с подтверждением
    await cb.message.delete()

    order = add_order(cocktail, user.model_dump())
    await send_all_orders_to_barmen(cb.bot)

    await cb.message.answer(
        f"✅ <b>Заказ принят!</b>\n\n"
        f"🧾 Номер заказа: <b>#{order['id']}</b>\n"
        f"🍸 {cocktail['name']}\n"
        f"💰 Цена: <b>{cocktail['price']} русских рублей</b>\n\n"
        "Я сообщу, когда он будет готов.",
        parse_mode="HTML"
    )

    await cb.answer("Заказ подтверждён ✅")


@router.callback_query(F.data == "cancel_order")
async def cancel_order_cb(cb: types.CallbackQuery):
    await cb.message.delete()
    await cb.answer("Заказ отменён ❌")



@router.message(Command("order"))
async def order_cmd(msg: types.Message, command: CommandObject):
    if not command.args:
        await msg.answer("❗ Укажи код коктейля: /order 1")
        return

    try:
        cocktail_id = int(command.args.strip())
    except ValueError:
        await msg.answer("❗ Код должен быть числом.")
        return

    cocktail = get_cocktail_by_id(cocktail_id)

    if not cocktail:
        await msg.answer("❌ Коктейль не найден.")
        return

    if not cocktail["available"]:
        await msg.answer("⛔ Этот коктейль сейчас недоступен.")
        return

    order = add_order(cocktail, msg.from_user.model_dump())
    await send_all_orders_to_barmen(msg.bot)

    await msg.answer(
        f"✅ Заказ принят!\n"
        f"🍸 {cocktail['name']}\n"
        f"Номер заказа: {order['id']}\n"
        f"Я сообщу, когда он будет готов."
    )

    text = (
        f"🆕 <b>Новый заказ #{order['id']}</b>\n"
        f"🍸 {order['cocktail_name']}\n"
        f"👤 @{order['username'] or order['user_id']}"
    )

    for barman_id in BARMAN_IDS:
        await msg.bot.send_message(
            chat_id=barman_id,
            text=text,
            reply_markup=ready_keyboard(order["id"]),
            parse_mode="HTML"
        )


def ready_keyboard(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Заказ готов",
                    callback_data=f"order_ready:{order_id}"
                )
            ]
        ]
    )

@router.callback_query(F.data.startswith("order_ready:"))
async def order_ready_cb(cb: types.CallbackQuery):
    if cb.from_user.id not in BARMAN_IDS:
        await cb.answer("⛔ Недостаточно прав", show_alert=True)
        return

    order_id = int(cb.data.split(":")[1])
    order = delete_order(order_id)

    if not order:
        await cb.answer("❌ Заказ уже закрыт", show_alert=True)
        return

    # уведомляем клиента
    await cb.bot.send_message(
        chat_id=order["user_id"],
        text=(
            f"✅ <b>Заказ готов!</b>\n\n"
            f"🧾 Номер заказа: <b>#{order['id']}</b>\n"
            f"🍸 Коктейль: <b>{order['cocktail_name']}</b>"
        ),
        parse_mode="HTML"
    )

    # обновляем сообщение бармена
    await cb.message.edit_text(
        cb.message.text + "\n\n✅ <b>ГОТОВО</b>",
        parse_mode="HTML"
    )

    await cb.answer("Готово ✅")


@router.message(Command("show_orders"))
async def show_orders_cmd(msg: types.Message):
    if msg.from_user.id not in BARMAN_IDS:
        await msg.answer("⛔ Недостаточно прав.")
        return

    orders = get_orders()

    if not orders:
        await msg.answer("📭 Активных заказов нет.")
        return

    for order in orders:
        text = (
            f"🧾 <b>Заказ #{order['id']}</b>\n"
            f"🍸 {order['cocktail_name']}\n"
            f"👤 @{order['username'] or order['user_id']}"
        )

        await msg.answer(
            text,
            reply_markup=ready_keyboard(order["id"]),
            parse_mode="HTML"
        )


@router.message(Command("delete"))
async def delete_cocktail_cmd(msg: types.Message, command: CommandObject):
    if msg.from_user.id not in BARMAN_IDS:
        return  # тихо игнорируем

    if not command.args:
        await msg.answer("Укажи код коктейля: delete <id>")
        return

    try:
        cocktail_id = int(command.args.strip())
    except ValueError:
        await msg.answer("Код должен быть числом.")
        return

    success = set_cocktail_availability(cocktail_id, False)

    if success:
        await msg.answer(f"❌ Коктейль #{cocktail_id} помечен как недоступный.")
    else:
        await msg.answer("Коктейль с таким кодом не найден.")



@router.message(Command("restore"))
async def restore_cocktail_cmd(msg: types.Message, command: CommandObject):
    if msg.from_user.id not in BARMAN_IDS:
        return

    if not command.args:
        await msg.answer("Укажи код коктейля: restore <id>")
        return

    try:
        cocktail_id = int(command.args.strip())
    except ValueError:
        await msg.answer("Код должен быть числом.")
        return

    success = set_cocktail_availability(cocktail_id, True)

    if success:
        await msg.answer(f"✅ Коктейль #{cocktail_id} снова доступен.")
    else:
        await msg.answer("Коктейль с таким кодом не найден.")

async def send_all_orders_to_barmen(bot):
    orders = get_orders()

    if not orders:
        for barman_id in BARMAN_IDS:
            await bot.send_message(barman_id, "📭 Активных заказов нет.")
        return

    for barman_id in BARMAN_IDS:
        for order in orders:
            text = (
                f"🧾 <b>Заказ #{order['id']}</b>\n"
                f"🍸 {order['cocktail_name']}\n"
                f"👤 @{order['username'] or order['user_id']}"
            )

            await bot.send_message(
                chat_id=barman_id,
                text=text,
                reply_markup=ready_keyboard(order["id"]),
                parse_mode="HTML"
            )



def confirm_keyboard(cocktail_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить заказ",
                    callback_data=f"confirm_order:{cocktail_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="cancel_order"
                )
            ]
        ]
    )


def order_image_keyboard(cocktail_id: int):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🍸 Заказать",
                    callback_data=f"order:{cocktail_id}"
                )
            ]
        ]
    )



@router.message(Command("donate"))
async def donate_cmd(msg: types.Message):
    image_path = Path("assets") / "donate_qr.jpg"

    if not image_path.exists():
        await msg.answer("❌ QR-код для доната не найден.")
        return

    caption = (
        "❤️ <b>Поддержка проекта</b>\n\n"
        "Буду признателен за поддержку в <b>100 крон</b>"
    )

    await msg.bot.send_photo(
        chat_id=msg.chat.id,
        photo=FSInputFile(image_path),
        caption=caption,
        parse_mode="HTML"
    )