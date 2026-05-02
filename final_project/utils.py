from aiogram.fsm.state import State, StatesGroup
from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder

class DifficultyCallback(CallbackData, prefix="task_diff"):
    level: int

class PriorityCallback(CallbackData, prefix="task_prior"):
    level: int

class MainForm(StatesGroup):
    day_schedule = State()
    grade = State()
    road_time = State()
    school_schedule = State()
    fixed_tasks = State()
    task_schedules = State()
    flexible_tasks = State()
    processing = State()

async def process_schedule(message):
    schedule = message.text.replace("—", "-").split("-")
    try:
        schedule = [int(item) for s in schedule for item in s.split(":")]
    except ValueError:
        await message.answer(
                "Указан неверный формат времени. Пожалуйста, вводите в поле ввода только цифры, без букв, например: 7:00 - 22:30."
            )
        return

    if len(schedule) != 4:
        await message.answer(
                "Указан неверный формат времени. Пожалуйста, введите данные в формате ЧЧ:ММ - ЧЧ:ММ, например: 7:00 - 22:30."
            )
        return

    h1, m1, h2, m2 = schedule
    if not (0 <= h1 <= 23 and 0 <= h2 <= 23):
        await message.answer(
                "Указан неверный формат времени. Пожалуйста, вводите часы в диапазоне от 0 до 23 включительно."
            )
        return
    elif not (0 <= m1 <= 59 and 0 <= m2 <= 59):
        await message.answer(
                "Указан неверный формат времени. Пожалуйста, вводите минуты в диапазоне от 0 до 59 включительно."
            )
        return
    elif h1 * 60 + m1 >= h2 * 60 + m2:
        await message.answer(
                "Время начала временного промежутка не должно совпадать с концом или следовать после него. Пожалуйста, укажите корректный временной интервал, например: 7:00 - 22:30."
            )
        return

    return schedule

async def send_task_diff_step(message, state, flexible_tasks):
    data = await state.get_data()
    current_id = data.get("current_id", 0)
    if current_id >= len(flexible_tasks):
        await state.update_data(current_id=0)
        await send_task_prior_step(message, state, flexible_tasks)
        return

    await message.answer(
            f"Выберите сложность для задачи: **{flexible_tasks[current_id]}**",
            reply_markup=get_difficulty_kb(),
            parse_mode="Markdown"
        )
    # await state.update_data(current_id=current_id+1)

async def send_task_prior_step(message, state, flexible_tasks):
    data = await state.get_data()
    current_id = data.get("current_id", 0)
    if current_id >= len(flexible_tasks):
        await message.answer(
                "Все задачи без расписания настроены!"
            )
        await state.update_data(current_id=0)

        await state.set_state(None)
        return

    await message.answer(
            f"Выберите приоритет для задачи: **{flexible_tasks[current_id]}**",
            reply_markup=get_priority_kb(),
            parse_mode="Markdown"
        )
    # await state.update_data(current_id=current_id+1)

async def send_fixed_task_step(message, state, fixed_tasks):
    data = await state.get_data()
    current_id = data.get("current_id", 0)
    if current_id >= len(fixed_tasks):
        await message.answer(
                "Все задачи с расписанием настроены!"
            )
        await message.answer(
                "Введите задачи без четкого временного расписания. Когда закончите, напишите 'Готово'."
            )
        await state.update_data(current_id=0)
        await state.set_state(MainForm.flexible_tasks)
        return

    await message.answer(
            f"Напишите расписание для задачи: {fixed_tasks[current_id]}",
        )

def get_difficulty_kb():
    builder = InlineKeyboardBuilder()

    for i in range(1, 6):
        builder.button(
                text=str(i),
                callback_data=DifficultyCallback(level=i)
            )

    builder.adjust(3)
    return builder.as_markup()

def get_priority_kb():
    builder = InlineKeyboardBuilder()

    for i in range(1, 6):
        builder.button(
                text=str(i),
                callback_data=PriorityCallback(level=i)
            )

    builder.adjust(3)
    return builder.as_markup()

def is_s1_in_s2(s1, s2):
    h1, m1, h2, m2 = s1
    s1_t1 = h1 * 60 + m1
    s1_t2 = h2 * 60 + m2
    h1, m1, h2, m2 = s2
    s2_t1 = h1 * 60 + m1
    s2_t2 = h2 * 60 + m2

    return s1_t1 >= s2_t1 and s1_t2 <= s2_t2

def is_s1_out_s2(s1, s2):
    h1, m1, h2, m2 = s1
    s1_t1 = h1 * 60 + m1
    s1_t2 = h2 * 60 + m2
    h1, m1, h2, m2 = s2
    s2_t1 = h1 * 60 + m1
    s2_t2 = h2 * 60 + m2

    return s1_t2 <= s2_t1 or s2_t2 <= s1_t1

def schedule_to_min(schedule):
    h1, m1, h2, m2 = schedule
    return h2 * 60 + m2 - h1 * 60 - m1

def schedule_to_interval(schedule):
    h1, m1, h2, m2 = schedule
    return h1 * 60 + m1, h2 * 60 + m2

def schedule_to_str(schedule):
    if not schedule:
        return "не указано"
    h1, m1, h2, m2 = schedule
    return f"{h1:02d}:{m1:02d} - {h2:02d}:{m2:02d}"

def interval_to_schedule(interval):
    m1, m2 = interval
    return m1 // 60, m1 % 60, m2 // 60, m2 % 60

