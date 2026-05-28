from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import main_menu

router = Router(name="common")

WELCOME = (
    "👋 Админ-бот Job Board.\n\n"
    "Управляйте вакансиями, смотрите кандидатов и статистику прямо в Telegram.\n\n"
    "Выберите действие:"
)

HELP = (
    "<b>Команды</b>\n"
    "/menu — главное меню\n"
    "/jobs — список вакансий\n"
    "/stats — статистика заявок\n"
    "/cancel — выйти из мастера создания или редактирования\n"
    "/help — эта справка\n\n"
    "Все действия дублируются inline-кнопками."
)


@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(WELCOME, reply_markup=main_menu())


@router.callback_query(F.data == "menu")
async def cb_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if call.message is not None:
        await call.message.edit_text(WELCOME, reply_markup=main_menu())
    await call.answer()


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP, reply_markup=main_menu())


@router.callback_query(F.data == "help")
async def cb_help(call: CallbackQuery) -> None:
    if call.message is not None:
        await call.message.edit_text(HELP, reply_markup=main_menu())
    await call.answer()


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Отменено.", reply_markup=main_menu())
