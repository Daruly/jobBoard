from typing import Any

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import back_to_menu
from app.bot.service import stats

router = Router(name="stats")


def _format(data: dict[str, Any]) -> str:
    by_day = data["last_7_days"]
    max_count = max((d["count"] for d in by_day), default=0)
    lines: list[str] = []
    for d in by_day:
        filled = int(round((d["count"] / max_count) * 10)) if max_count else 0
        bar = "█" * filled + "░" * (10 - filled)
        lines.append(f"{d['date']}  {bar}  {d['count']}")
    chart = "\n".join(lines) if lines else "нет данных"
    return (
        "📊 <b>Статистика заявок</b>\n\n"
        f"Сегодня: <b>{data['today']}</b>\n"
        f"За 7 дней: <b>{data['week']}</b>\n\n"
        f"<pre>{chart}</pre>"
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    await message.answer(_format(await stats()), reply_markup=back_to_menu())


@router.callback_query(F.data == "stats:show")
async def cb_stats(call: CallbackQuery) -> None:
    if call.message is not None:
        await call.message.edit_text(_format(await stats()), reply_markup=back_to_menu())
    await call.answer()
