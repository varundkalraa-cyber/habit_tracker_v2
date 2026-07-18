# this function will receive tasks as list for all 3 domains and will grade it as W/L/MVD using thresholds or min task done

def compute_domain(tasks : list[dict], minimum : int, mvd_tasks : list[dict], mvd_status: bool) -> str:
    if mvd_status:
        if not mvd_tasks:
            raise ValueError("MVD mode enabled but no MVD tasks provided")

        elif sum([1 for i in mvd_tasks if i['done'] == False]) >= 1:
            return 'LOSS'

        else:
            return 'MVD'

    else:
        tasks_done = len([i for i in tasks if i['done'] == True])
        if tasks_done < minimum:
            return 'LOSS'

        else:
            return 'WIN'