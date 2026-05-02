from typing import final
from aiogram import Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from utils import MainForm, schedule_to_interval, schedule_to_str, send_fixed_task_step
from utils import process_schedule, is_s1_in_s2, schedule_to_min, interval_to_schedule
import json
# import torch
import nn
import db
import asyncio

router = Router()

@router.message(Command("generate"))
async def cmd_generate(message: types.Message, state: FSMContext):
    data = await state.get_data()

    day_schedule = data.get("day_schedule")
    school_schedule = data.get("school_schedule")
    task_schedules = data.get("task_schedules")
    fixed_tasks = data.get("fixed_tasks")
    road_time = data.get("road_time")
    diff = data.get("task_diffs")
    prior = data.get("task_priors")
    flexible_tasks = data.get("flexible_tasks")

    if not  (
            day_schedule and
            school_schedule and
            task_schedules and
            fixed_tasks and
            road_time and
            diff and
            prior and
            flexible_tasks
            ):
        await message.answer(
                "Пожалуйста, заполните данные командой /start."
            )
        await state.set_state(None)
        return

    await message.answer(
            "Расписание генерируется..."
        )

    day_time = schedule_to_min(day_schedule)
    school_time = schedule_to_min(school_schedule)
    task_times = [schedule_to_min(s) for s in task_schedules]

    total_time = day_time - road_time - school_time - sum(task_times)
    tasks_num = len(diff)

    task_durations, _ = await asyncio.to_thread(nn.get_model_pred, diff, prior, total_time, tasks_num)

    day_interval = schedule_to_interval(day_schedule)
    school_interval = schedule_to_interval(school_schedule)
    road_interval = (school_interval[0] - road_time, school_interval[0])
    task_intervals = [schedule_to_interval(s) for s in task_schedules]
    busy_intervals = [(0, day_interval[0])] + [road_interval] + [school_interval] + task_intervals + [(day_interval[1], 1440)]
    print(f"busy_intervals: {busy_intervals}")
    processed_durations = await asyncio.to_thread(nn.process_task_durations, task_durations, prior, total_time, busy_intervals, 1)

    await message.answer(
            f"Общее свободное время: {total_time} мин"
        )
    await message.answer(
            f"{"\n".join(f"Продолжительность задачи {flexible_tasks[i]}: {processed_durations[i][2]}" for i in range(tasks_num))}\n"
        )

    final_schedule = []
    final_schedule.append((interval_to_schedule(road_interval), "сборы, дорога"))
    final_schedule.append((school_schedule, "учеба"))
    for i in range(len(fixed_tasks)):
        final_schedule.append((task_schedules[i], fixed_tasks[i]))
    for i in range(len(flexible_tasks)):
        final_schedule.append((interval_to_schedule((processed_durations[i][1], processed_durations[i][3])), flexible_tasks[i]))

    final_schedule = sorted(final_schedule, key=lambda x: x[0][0] * 60 + x[0][1])

    await message.answer(
            "Итоговое расписание:\n"
            f"{"\n".join(f"{schedule_to_str(s[0])}: {s[1]}" for s in final_schedule)}"
        )

    sql_query = """
        INSERT INTO users (user_id, schedule)
        VALUES (?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            schedule=excluded.schedule;
    """

    user_id = message.from_user.id
    final_data = json.dumps(final_schedule)
    await db.execute_query(sql_query, (user_id, final_data))
    await message.answer("Расписание успешно сохранено в базу данных!")
    # await state.update_data(total_time=total_time)
    # await state.update_data(task_durations=task_durations)

@router.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    if await state.get_data() != None:
        await state.clear()
    await message.answer(
            "Привет! Я твой ИИ-тайм-менеджер. \n"
            "Для начала работы мне необходима информация о тебе и твоем режиме дня."
        )
    await message.answer(
            "Введите ваш класс обучения, например: 9."
        )
    await state.set_state(MainForm.grade)

@router.message(Command("reset"))
async def cmd_reset(state: FSMContext):
    if await state.get_data() != None:
        await state.clear()

@router.message(Command("get_schedule"))
async def cmd_get_schedule(message: types.Message, state: FSMContext):
    user_id = message.from_user.id

    sql_query = "SELECT schedule FROM users WHERE user_id = ?"
    
    rows = await db.fetch_query(sql_query, (user_id,))

    if not rows:
        await message.answer("Данные отсутствуют. Пожалуйста, заполните данные командой /start.")
        return

    print(rows[0])
    schedule = json.loads(rows[0][0])

    await message.answer(
            "Итоговое расписание:\n"
            f"{"\n".join(f"{schedule_to_str(s[0])}: {s[1]}" for s in schedule)}"
        )

@router.message(Command("review"))
async def cmd_review(message: types.Message, state: FSMContext):
    data = await state.get_data()

    grade = data.get("grade", "не указан")
    day_schedule = data.get("day_schedule")
    road_time = data.get("road_time", "не указано")
    school_schedule = data.get("school_schedule")

    flexible_tasks = data.get("flexible_tasks", [])
    fixed_tasks = data.get("fixed_tasks", [])
    task_diffs = data.get("task_diffs", [])
    task_priors = data.get("task_priors", [])
    task_schedules = data.get("task_schedules", [])
    fixed_tasks_len = len(fixed_tasks)
    flexible_tasks_len = len(flexible_tasks)

    fixed_str = "\n".join(f"📌 {fixed_tasks[i]}, время: {schedule_to_str(task_schedules[i])}" for i in range(fixed_tasks_len))
    flexible_str = "\n".join(f"⏰ {flexible_tasks[i]},\n\tсложность: {task_diffs[i]}\n\tприоритет: {task_priors[i]}" for i in range(flexible_tasks_len))

    if not flexible_str:
        flexible_str = "не указаны"
    if not fixed_str:
        fixed_str = "не указаны"

    print(day_schedule)
    await message.answer(
            f"Ваш класс: {grade}\n"
            f"Ваш режим дня: {schedule_to_str(day_schedule)}\n"
            f"Ваше время на сборы, дорогу: {road_time} минут\n"
            f"Ваш режим обучения: {schedule_to_str(school_schedule)}\n"
            "Ваши задачи без расписания:\n"
            f"{flexible_str}\n"
            "Ваши задачи с расписанием:\n"
            f"{fixed_str}"
        )

@router.message(MainForm.grade)
async def input_grade(message: types.Message, state: FSMContext):
    try:
        grade_num = int(message.text)
        print(f"grade_num = {grade_num}")
        if not 1 <= grade_num <= 11:
            await message.answer("Пожалуйста, введите номер класса в диапазоне от 1 до 11.")
            return
        await state.update_data(grade=grade_num)
    except ValueError:
        await message.answer("Пожалуйста, введите номер класса, например: 9.")
        return

    await message.answer(
            "Предоставьте желаемое время подъема и отхода ко сну в формате ЧЧ:ММ - ЧЧ:ММ, например: 7:00 - 22:30."
        )
    await state.set_state(MainForm.day_schedule)

@router.message(MainForm.day_schedule)
async def input_day_schedule(message: types.Message, state: FSMContext):
    day_schedule = await process_schedule(message)
    if not day_schedule:
        return
    print(f"day_schedule = {schedule_to_str(day_schedule)}")
            
    await state.update_data(day_schedule=day_schedule)
    await message.answer(
            "Укажите время на сборы и дорогу до школы в минутах, например: 15."
        )
    await state.set_state(MainForm.road_time)

@router.message(MainForm.road_time)
async def input_road_time(message: types.Message, state: FSMContext):
    try:
        await state.update_data(road_time=int(message.text))
        print(f"road_time = {message.text}")
    except ValueError:
        await message.answer("Пожалуйста, введите число минут, например: 45.")
        return
    await message.answer(
            "Укажите начало и конец ваших занятий в школе в формате ЧЧ:ММ - ЧЧ:ММ, например: 8:30 - 15:10."
        )
    await state.set_state(MainForm.school_schedule)

@router.message(MainForm.school_schedule)
async def input_school_schedule(message: types.Message, state: FSMContext):
    data = await state.get_data()
    day_schedule = data.get("day_schedule")
    school_schedule = await process_schedule(message)
    if not school_schedule:
        return
    print(f"school_schedule = {schedule_to_str(school_schedule)}")

    road_time = data.get("road_time")
    if schedule_to_interval(school_schedule)[0] - schedule_to_interval(day_schedule)[0] < road_time:
        await message.answer(
                "Время на сборы и дорогу до школы должно входить в промежуток от начала дня до начала школьных занятий. Пожалуйста, введите правильный школьный режим."
            )
        return

    if not is_s1_in_s2(school_schedule, day_schedule):
        await message.answer(
                "Школьный режим не должен пересекаться с режимом дня. Пожалуйста, введите правильный временной промежуток."
            )
        return

    await state.update_data(school_schedule=school_schedule)
    await message.answer(
            "Введите задачи, у которых четко задано расписание, например: плавание. Когда закончите, напишите 'Готово'."
        )

    await state.set_state(MainForm.fixed_tasks)

@router.message(MainForm.fixed_tasks)
async def input_fixed_tasks(message: types.Message, state: FSMContext):
    data = await state.get_data()
    fixed_tasks = data.get("fixed_tasks", [])
    print(f"fixed_task = {message.text}")
    if message.text.lower() == "готово":
        if not fixed_tasks:
            await message.answer(
                    "Вы не ввели ни одной задачи.\n"
                    "Введите задачи, у которых четко задано расписание, например: плавание. Когда закончите, напишите 'Готово'."
                )
            return

        await send_fixed_task_step(message, state, fixed_tasks)
        await state.set_state(MainForm.task_schedules)
        return

    fixed_tasks.append(message.text)
    await state.update_data(fixed_tasks=fixed_tasks)

