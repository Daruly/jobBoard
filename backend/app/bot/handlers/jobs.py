from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import (
    back_to_menu,
    confirm_create,
    confirm_delete,
    job_actions,
    jobs_list,
    main_menu,
)
from app.bot.service import (
    count_applications,
    create_job,
    delete_job,
    get_job,
    list_jobs,
    toggle_job_status,
    update_job_field,
    views_for,
)
from app.bot.states import CreateJob, EditJob
from app.db import AsyncSessionLocal
from app.models import Job

router = Router(name="jobs")

EDIT_LABELS: dict[str, str] = {
    "title": "Название",
    "location": "Локация",
    "description": "Описание",
}


def _format_card(job: Job, views: int, apps: int) -> str:
    status = "🟢 Open" if job.is_open else "🔴 Closed"
    location = job.location if job.location else "—"
    desc = job.description if len(job.description) <= 800 else job.description[:800] + "…"
    return (
        f"<b>{escape(job.title)}</b>\n"
        f"Status: {status}\n"
        f"Location: {escape(location)}\n"
        f"👁 Views: {views} · 👥 Applications: {apps}\n\n"
        f"{escape(desc)}"
    )


# ─── List & view ──────────────────────────────────────────────────────────────


@router.message(Command("jobs"))
async def cmd_jobs(message: Message) -> None:
    await _render_list(message, page=0, edit=False)


@router.callback_query(F.data.startswith("jobs:list:"))
async def cb_jobs_list(call: CallbackQuery) -> None:
    page = int(call.data.rsplit(":", 1)[-1])
    if call.message is not None:
        await _render_list(call.message, page=page, edit=True)
    await call.answer()


async def _render_list(target: Message, page: int, edit: bool) -> None:
    async with AsyncSessionLocal() as session:
        rows, has_next = await list_jobs(session, page)
    if not rows and page == 0:
        text = "Пока вакансий нет. Создайте первую через меню."
        kb = main_menu()
    else:
        text = f"📋 <b>Вакансии</b> · стр. {page + 1}"
        kb = jobs_list(rows, page, has_next)
    if edit:
        await target.edit_text(text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("jobs:view:"))
async def cb_jobs_view(call: CallbackQuery) -> None:
    job_id = int(call.data.rsplit(":", 1)[-1])
    async with AsyncSessionLocal() as session:
        job = await get_job(session, job_id)
        if job is None:
            await call.answer("Вакансия не найдена", show_alert=True)
            return
        apps_count = await count_applications(session, job_id)
    views = (await views_for([job_id])).get(job_id, 0)
    if call.message is not None:
        await call.message.edit_text(
            _format_card(job, views, apps_count),
            reply_markup=job_actions(job_id, job.is_open, apps_count),
        )
    await call.answer()


# ─── Toggle open/closed ───────────────────────────────────────────────────────


@router.callback_query(F.data.startswith("jobs:toggle:"))
async def cb_toggle(call: CallbackQuery) -> None:
    job_id = int(call.data.rsplit(":", 1)[-1])
    async with AsyncSessionLocal() as session:
        job = await toggle_job_status(session, job_id)
        if job is None:
            await call.answer("Вакансия не найдена", show_alert=True)
            return
        apps_count = await count_applications(session, job_id)
    views = (await views_for([job_id])).get(job_id, 0)
    if call.message is not None:
        await call.message.edit_text(
            _format_card(job, views, apps_count),
            reply_markup=job_actions(job_id, job.is_open, apps_count),
        )
    await call.answer("Статус обновлён")


# ─── Delete (with confirm) ────────────────────────────────────────────────────


@router.callback_query(F.data.startswith("jobs:delete_confirm:"))
async def cb_delete_confirm(call: CallbackQuery) -> None:
    job_id = int(call.data.rsplit(":", 1)[-1])
    if call.message is not None:
        await call.message.edit_text(
            "⚠️ Удалить вакансию вместе со всеми заявками? Действие необратимо.",
            reply_markup=confirm_delete(job_id),
        )
    await call.answer()


@router.callback_query(F.data.startswith("jobs:delete:"))
async def cb_delete(call: CallbackQuery) -> None:
    job_id = int(call.data.rsplit(":", 1)[-1])
    async with AsyncSessionLocal() as session:
        ok = await delete_job(session, job_id)
    if not ok:
        await call.answer("Уже удалена", show_alert=True)
        return
    if call.message is not None:
        await call.message.edit_text("✅ Вакансия удалена.", reply_markup=back_to_menu())
    await call.answer()


# ─── Edit one field ───────────────────────────────────────────────────────────


@router.callback_query(F.data.startswith("jobs:edit:"))
async def cb_edit_start(call: CallbackQuery, state: FSMContext) -> None:
    _, _, job_id_s, field = call.data.split(":")
    if field not in EDIT_LABELS:
        await call.answer("Неизвестное поле", show_alert=True)
        return
    await state.set_state(EditJob.waiting_value)
    await state.update_data(job_id=int(job_id_s), field=field)
    hint = " (пустая строка или «-» = очистить)" if field == "location" else ""
    if call.message is not None:
        await call.message.answer(
            f"Введите новое значение для поля «{EDIT_LABELS[field]}»{hint}.\n"
            "/cancel — отменить."
        )
    await call.answer()


@router.message(EditJob.waiting_value)
async def msg_edit_apply(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    job_id: int = data["job_id"]
    field: str = data["field"]
    raw = (message.text or "").strip()
    value: str | None
    if field == "location":
        value = None if raw in {"", "-", "—"} else raw
    else:
        if not raw:
            await message.answer("Пустое значение недопустимо. Введите ещё раз или /cancel.")
            return
        value = raw
    async with AsyncSessionLocal() as session:
        job = await update_job_field(session, job_id, field, value)
    await state.clear()
    if job is None:
        await message.answer("Вакансия не найдена.", reply_markup=main_menu())
        return
    await message.answer(
        f"✅ Обновлено: {EDIT_LABELS[field]}.", reply_markup=back_to_menu()
    )


# ─── Create wizard ────────────────────────────────────────────────────────────


@router.callback_query(F.data == "jobs:create")
async def cb_create_start(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CreateJob.title)
    if call.message is not None:
        await call.message.answer("Шаг 1/3. Название вакансии. /cancel — отмена.")
    await call.answer()


@router.message(CreateJob.title)
async def msg_create_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()
    if not title:
        await message.answer("Название не может быть пустым. Введите ещё раз.")
        return
    await state.update_data(title=title)
    await state.set_state(CreateJob.location)
    await message.answer("Шаг 2/3. Локация (или «-» чтобы пропустить).")


@router.message(CreateJob.location)
async def msg_create_location(message: Message, state: FSMContext) -> None:
    raw = (message.text or "").strip()
    location = None if raw in {"-", "—", ""} else raw
    await state.update_data(location=location)
    await state.set_state(CreateJob.description)
    await message.answer("Шаг 3/3. Описание вакансии.")


@router.message(CreateJob.description)
async def msg_create_description(message: Message, state: FSMContext) -> None:
    desc = (message.text or "").strip()
    if not desc:
        await message.answer("Описание не может быть пустым. Введите ещё раз.")
        return
    await state.update_data(description=desc)
    data = await state.get_data()
    preview = (
        f"<b>{escape(data['title'])}</b>\n"
        f"Локация: {escape(data['location'] or '—')}\n\n"
        f"{escape(data['description'])}\n\n"
        f"Создать вакансию?"
    )
    await state.set_state(CreateJob.confirm)
    await message.answer(preview, reply_markup=confirm_create())


@router.callback_query(F.data == "jobs:create:save", CreateJob.confirm)
async def cb_create_save(call: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    async with AsyncSessionLocal() as session:
        job = await create_job(
            session,
            title=data["title"],
            location=data["location"],
            description=data["description"],
        )
    await state.clear()
    if call.message is not None:
        await call.message.edit_text(
            f"✅ Вакансия #{job.id} создана.", reply_markup=back_to_menu()
        )
    await call.answer()


@router.callback_query(F.data == "jobs:create:cancel", CreateJob.confirm)
async def cb_create_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if call.message is not None:
        await call.message.edit_text("Отменено.", reply_markup=main_menu())
    await call.answer()
