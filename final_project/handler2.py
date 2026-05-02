from aiogram import Bot, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from pydantic import PrivateAttr
from utils import MainForm, DifficultyCallback, PriorityCallback, interval_to_schedule, is_s1_out_s2, schedule_to_str
from utils import send_task_diff_step, send_task_prior_step, send_fixed_task_step
from utils import get_difficulty_kb, process_schedule, is_s1_in_s2, schedule_to_interval
import asyncio

router = Router()

@router.message(MainForm.processing)
async def processing(message: types.Message):
    await message.delete()
    return

@router.message(MainForm.task_schedules)
async def input_task_schedules(message: types.Message, state: FSMContext):
    data = await state.get_data()

    task_schedules = data.get("task_schedules", [])
    fixed_tasks = data.get("fixed_tasks", [])
    day_schedule = data.get("day_schedule")
    school_schedule = data.get("school_schedule")
    road_time = data.get("road_time", 0)

    schedule = await process_schedule(message)
    if not schedule:
        return
    print(f"schedule = {schedule_to_str(schedule)}")
    if not is_s1_in_s2(schedule, day_schedule):
        await message.answer(
                "Заданный временной диапазон должен входить в режим дня. Пожалуйста, введите правильный временной промежуток."
            )
        return
    if not is_s1_out_s2(schedule, school_schedule):
        await message.answer(
                "Заданный временной диапазон не должен накладываться на школьное расписание (допускается только касание границ). Пожалуйста, введите правильный временной промежуток."
            )
        return
    school_interval = schedule_to_interval(school_schedule)
    road_interval = (school_interval[0] - road_time, school_interval[0])
    road_schedule = interval_to_schedule(road_interval)
    if not is_s1_out_s2(schedule, road_schedule):
        await message.answer(
                "Заданный временной диапазон не должен накладываться на время на сборы и дорогу (допускается только касание границ). Пожалуйста, введите правильный временной промежуток."
            )
        return
    for s in task_schedules:
        if not is_s1_out_s2(schedule, s):
            await message.answer(
                    "Заданный временной диапазон не должен накладываться на другие (допускается только касание границ). Пожалуйста, введите правильный временной промежуток."
                )
            return

    task_schedules.append(schedule)
    current_id = data.get("current_id", 0)
    await state.update_data(current_id=current_id+1)
    await state.update_data(task_schedules=task_schedules)

    await send_fixed_task_step(message, state, fixed_tasks)

@router.message(MainForm.flexible_tasks)
async def input_flexible_tasks(message: types.Message, state: FSMContext):
    data = await state.get_data()
    flexible_tasks = data.get("flexible_tasks", [])
    print(f"flexible_tasks = {flexible_tasks}")

    if message.text.lower() == "готово":
        if not flexible_tasks:
            await message.answer(
                    "Вы не ввели ни одной задачи.\n"
                    "Введите задачи без четкого временного расписания. Когда закончите, напишите 'Готово'."
                )
            return

        await state.set_state(MainForm.processing)
        await send_task_diff_step(message, state, flexible_tasks)
        return

    flexible_tasks.append(message.text)
    await state.update_data(flexible_tasks=flexible_tasks)


@router.callback_query(DifficultyCallback.filter())
async def process_difficulty(callback: types.CallbackQuery, callback_data: DifficultyCallback, state: FSMContext):
    await callback.message.edit_reply_markup(reply_markup=None)

    data = await state.get_data()
    level = callback_data.level
    flexible_tasks = data.get("flexible_tasks", [])
    current_id = data.get("current_id")
    
    await callback.message.edit_text(f"Для задачи '{flexible_tasks[current_id]}' выбрана сложность: {level}")
    
    task_diffs = data.get("task_diffs", [])
    task_diffs.append(level)
    await state.update_data(task_diffs=task_diffs)

    await state.update_data(current_id=current_id+1)
    await send_task_diff_step(callback.message, state, flexible_tasks)

    await callback.answer()

@router.callback_query(PriorityCallback.filter())
async def process_priority(callback: types.CallbackQuery, callback_data: PriorityCallback, state: FSMContext):
    await callback.message.edit_reply_markup(reply_markup=None)

    data = await state.get_data()
    level = callback_data.level
    flexible_tasks = data.get("flexible_tasks", [])
    current_id = data.get("current_id")
    
    await callback.message.edit_text(f"Для задачи '{flexible_tasks[current_id]}' выбран приоритет: {level}")
    
    task_priors = data.get("task_priors", [])
    task_priors.append(level)
    await state.update_data(task_priors=task_priors)

    await state.update_data(current_id=current_id+1)
    await send_task_prior_step(callback.message, state, flexible_tasks)

    await callback.answer()
    
@router.message()
async def help(message: types.Message):
    await message.answer("Чтобы начать работу, напишите /start.")

