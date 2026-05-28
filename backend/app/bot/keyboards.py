from collections.abc import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.models import Job


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📋 Вакансии", callback_data="jobs:list:0")],
            [InlineKeyboardButton(text="➕ Создать вакансию", callback_data="jobs:create")],
            [InlineKeyboardButton(text="📊 Статистика", callback_data="stats:show")],
            [InlineKeyboardButton(text="❓ Помощь", callback_data="help")],
        ]
    )


def back_to_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Меню", callback_data="menu")],
        ]
    )


def jobs_list(jobs: Sequence[Job], page: int, has_next: bool) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for job in jobs:
        icon = "🟢" if job.is_open else "🔴"
        title = job.title if len(job.title) <= 50 else job.title[:47] + "…"
        rows.append(
            [InlineKeyboardButton(text=f"{icon} {title}", callback_data=f"jobs:view:{job.id}")]
        )
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(text="◀️ Назад", callback_data=f"jobs:list:{page - 1}")
        )
    if has_next:
        nav.append(
            InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"jobs:list:{page + 1}")
        )
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="🏠 Меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def job_actions(job_id: int, is_open: bool, applications_count: int) -> InlineKeyboardMarkup:
    toggle_text = "🔒 Закрыть" if is_open else "🔓 Открыть"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✏️ Title", callback_data=f"jobs:edit:{job_id}:title"
                ),
                InlineKeyboardButton(
                    text="✏️ Location", callback_data=f"jobs:edit:{job_id}:location"
                ),
            ],
            [
                InlineKeyboardButton(
                    text="✏️ Description",
                    callback_data=f"jobs:edit:{job_id}:description",
                )
            ],
            [InlineKeyboardButton(text=toggle_text, callback_data=f"jobs:toggle:{job_id}")],
            [
                InlineKeyboardButton(
                    text=f"👥 Кандидаты ({applications_count})",
                    callback_data=f"apps:list:{job_id}:0",
                )
            ],
            [
                InlineKeyboardButton(
                    text="🗑 Удалить", callback_data=f"jobs:delete_confirm:{job_id}"
                )
            ],
            [InlineKeyboardButton(text="⬅️ К списку", callback_data="jobs:list:0")],
        ]
    )


def confirm_delete(job_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, удалить", callback_data=f"jobs:delete:{job_id}")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data=f"jobs:view:{job_id}")],
        ]
    )


def confirm_create() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Создать", callback_data="jobs:create:save")],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="jobs:create:cancel")],
        ]
    )


def applications_nav(job_id: int, page: int, has_next: bool) -> InlineKeyboardMarkup:
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="◀️ Назад", callback_data=f"apps:list:{job_id}:{page - 1}"
            )
        )
    if has_next:
        nav.append(
            InlineKeyboardButton(
                text="Вперёд ▶️", callback_data=f"apps:list:{job_id}:{page + 1}"
            )
        )
    rows: list[list[InlineKeyboardButton]] = []
    if nav:
        rows.append(nav)
    rows.append(
        [InlineKeyboardButton(text="⬅️ К вакансии", callback_data=f"jobs:view:{job_id}")]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)
