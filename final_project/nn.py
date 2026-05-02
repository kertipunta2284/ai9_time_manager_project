import torch
import torch.nn as nn
import torch.nn.functional as F
import pandas as pd
import numpy as np
from ortools.sat.python import cp_model

class SchedulerNet(nn.Module):
    def __init__(self):
        super().__init__()

        self.task_encoder = nn.Sequential(
            nn.Linear(3, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU()
        )

        self.weight_layer = nn.Linear(32, 1)

    def forward(self, tasks):
        task_embeddings = self.task_encoder(tasks[:, :, [0, 1, 3]])
        raw_weights = self.weight_layer(task_embeddings).squeeze(-1)

        num_tasks = tasks[:, 0, 3].long()
        indices = torch.arange(raw_weights.size(1)).unsqueeze(0)
        mask = indices >= num_tasks.unsqueeze(1)

        raw_weights = raw_weights.masked_fill(mask, float("-inf"))
        task_proportions = F.softmax(raw_weights, dim=-1)
        total_time = tasks[:, :, 2][:, :1]
        task_durations = total_time * task_proportions

        return task_durations, task_proportions

model = SchedulerNet()
parameters = torch.load("scheduler_model.pth")
model.load_state_dict(parameters)

def get_model_pred(diff, prior, total_time, tasks_num):
    batch_tensor = torch.zeros(1, 64, 4, dtype=torch.float)
    batch_tensor[0, :tasks_num, 0] = torch.tensor(diff)
    batch_tensor[0, :tasks_num, 1] = torch.tensor(prior)
    batch_tensor[0, :tasks_num, 2] = total_time
    batch_tensor[0, :tasks_num, 3] = tasks_num

    with torch.no_grad():
        task_durats, task_props = model(batch_tensor)
    task_durats = task_durats.squeeze(0)[:tasks_num].tolist()
    task_props = task_props.squeeze(0)[:tasks_num].tolist()

    return task_durats, task_props

def process_task_durations(
    durat,
    prior,
    total_time,
    busy_intervals,
    step_minutes=5,
    ):
    model = cp_model.CpModel()
    tasks_num = len(durat)
    
    task_starts = []
    task_durats_vars = []
    task_ends = []
    task_intervals = []

    for i in range(tasks_num):
        pred_durat = int(round(durat[i]))
        
        max_steps = total_time // step_minutes
        step_var = model.new_int_var(0, max_steps, f'steps_task_{i}')
        durat_var = model.new_int_var(0, total_time, f'durat_task_{i}')
        model.add(durat_var == step_var * step_minutes)
        
        start_var = model.new_int_var(0, 1440, f'start_task_{i}')
        end_var = model.new_int_var(0, 1440, f'end_task_{i}')
        
        interval_var = model.new_interval_var(start_var, durat_var, end_var, f'interval_task_{i}')
        
        task_starts.append(start_var)
        task_durats_vars.append(durat_var)
        task_ends.append(end_var)
        task_intervals.append(interval_var)

    all_intervals = task_intervals + [
        model.new_fixed_size_interval_var(s, e - s, f'busy_block_{i}') 
        for i, (s, e) in enumerate(busy_intervals)
    ]
    model.add_no_overlap(all_intervals)
    model.add(sum(task_durats_vars) == total_time)

    penalties = []
    for i in range(tasks_num):
        pred = int(round(durat[i]))
        pr = prior[i]
        
        diff = model.new_int_var(0, 1440, f'diff_{i}')
        model.add(diff >= task_durats_vars[i] - pred)
        model.add(diff >= pred - task_durats_vars[i])
        
        penalties.append(diff * (pr * 2))

    model.minimize(sum(penalties))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 30.0
    status = solver.solve(model)

    results = []
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        for i in range(tasks_num):
            results.append((
                i,
                solver.Value(task_starts[i]),
                solver.Value(task_durats_vars[i]),
                solver.Value(task_ends[i])
            ))
    else:
        for i in range(tasks_num):
            pred = int(round(durat[i] / step_minutes)) * step_minutes
            results.append((
                i,
                None,
                pred,
                None
            ))
            
    return results

