from aiogram.fsm.state import State, StatesGroup


class CreateJob(StatesGroup):
    title = State()
    location = State()
    description = State()
    confirm = State()


class EditJob(StatesGroup):
    waiting_value = State()
