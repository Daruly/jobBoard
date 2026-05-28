from html import escape

from aiogram import F, Router
from aiogram.types import CallbackQuery

from app.bot.keyboards import applications_nav
from app.bot.service import list_applications
from app.db import AsyncSessionLocal

router = Router(name="applications")


@router.callback_query(F.data.startswith("apps:list:"))
async def cb_apps_list(call: CallbackQuery) -> None:
    _, _, job_id_s, page_s = call.data.split(":")
    job_id = int(job_id_s)
    page = int(page_s)
    async with AsyncSessionLocal() as session:
        rows, has_next = await list_applications(session, job_id, page)
    if not rows and page == 0:
        text = "Заявок пока нет."
    else:
        lines: list[str] = [
            f"<b>Кандидаты по вакансии #{job_id}</b> · стр. {page + 1}",
            "",
        ]
        for app in rows:
            message_preview = (
                app.message[:200] + ("…" if len(app.message) > 200 else "")
            )
            lines.append(
                f"• <b>{escape(app.name)}</b> — <code>{escape(app.email)}</code>\n"
                f"  <i>{app.created_at:%Y-%m-%d %H:%M} UTC</i>\n"
                f"  {escape(message_preview)}"
            )
            lines.append("")
        text = "\n".join(lines)
    if call.message is not None:
        await call.message.edit_text(text, reply_markup=applications_nav(job_id, page, has_next))
    await call.answer()
