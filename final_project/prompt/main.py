def process_task_durations(
    durat,
    prior,
    total_time,
    busy_intervals,
    step_minutes=5,
)
    model = cp_model.CpModel()
    tasks_num = len(durat)
    
    # for i, (b_start, b_end) in enumerate(busy_intervals):
    #     model.new_fixed_size_interval_var(b_start, b_end - b_start, f'busy_{i}')

    task_starts = []
    task_durats_vars = []
    task_ends = []
    task_intervals = []

    for i in range(tasks_num):
        pred_durat = int(round(durat[i]))
        
        # durat variable (must be a multiple of step_minutes)
        max_steps = total_time // step_minutes
        step_var = model.new_int_var(0, max_steps, f'steps_task_{i}')
        durat_var = model.new_int_var(0, total_time, f'durat_task_{i}')
        model.add(durat_var == step_var * step_minutes)
        
        # Start and End times within the 24-hour horizon (0 to 1440)
        start_var = model.new_int_var(0, 1440, f'start_task_{i}')
        end_var = model.new_int_var(0, 1440, f'end_task_{i}')
        
        # Create the interval variable linking start, durat, and end
        interval_var = model.new_interval_var(start_var, durat_var, end_var, f'interval_task_{i}')
        
        task_starts.append(start_var)
        task_durats_vars.append(durat_var)
        task_ends.append(end_var)
        task_intervals.append(interval_var)

    # 4. Enforce No Overlaps: Tasks and Busy times cannot overlap
    # We pass all task intervals + all busy intervals to addNoOverlap
    all_intervals = task_intervals + [
        model.new_fixed_size_interval_var(s, e - s, f'busy_block_{i}') 
        for i, (s, e) in enumerate(busy_intervals)
    ]
    model.add_no_overlap(all_intervals)

    # 5. Objective: Keep adjusted durats as close as possible to predictions
    penalties = []
    for i in range(tasks_num):
        pred = int(round(durat[i]))
        prior = priors[i]
        
        # Penalty for deviation
        diff = model.new_int_var(0, 1440, f'diff_{i}')
        model.add(diff >= task_durats_vars[i] - pred)
        model.add(diff >= pred - task_durats_vars[i])
        
        # Higher priority tasks resist durat reductions more strongly
        penalties.append(diff * (prior * 2))

    model.minimize(sum(penalties))

    # 6. Solve
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 3.0
    status = solver.solve(model)

    results = []
    if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
        for i in range(tasks_num):
            # task_index, start, durat, end
            results.append((
                i,
                solver.Value(task_starts[i]),
                solver.Value(task_durats_vars[i]),
                solver.Value(task_ends[i])
            ))
    else:
        # Fallback if unfeasible: simple rounding without scheduling
        for i in range(tasks_num):
            pred = int(round(durat[i] / step_minutes)) * step_minutes
            results.append((
                i,
                None,
                pred,
                None
            ))
            
    return results

