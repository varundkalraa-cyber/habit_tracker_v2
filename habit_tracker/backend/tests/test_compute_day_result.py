from app.logic.compute_day_result import compute_domain

# test_compute_day_result.py
import pytest

def make_task(done: bool):
    return {"done": done}

def test_mvd_mode_no_mvd_tasks_raises():
    with pytest.raises(ValueError) as exc:
        compute_domain(tasks=[make_task(True)], minimum=1, mvd_tasks=[], mvd_status=True)
    assert "MVD mode enabled but no MVD tasks provided" in str(exc.value)

def test_mvd_mode_incomplete_mvd_returns_loss():
    mvd_tasks = [make_task(True), make_task(False)]
    result = compute_domain(tasks=[make_task(True)], minimum=10, mvd_tasks=mvd_tasks, mvd_status=True)
    assert result == "LOSS"

def test_mvd_mode_all_done_returns_mvd():
    mvd_tasks = [make_task(True), make_task(True)]
    result = compute_domain(tasks=[make_task(False)], minimum=10, mvd_tasks=mvd_tasks, mvd_status=True)
    assert result == "MVD"

def test_non_mvd_less_than_minimum_returns_loss():
    tasks = [make_task(True), make_task(False)]
    result = compute_domain(tasks=tasks, minimum=2, mvd_tasks=[], mvd_status=False)
    assert result == "LOSS"

def test_non_mvd_equal_to_minimum_returns_win():
    tasks = [make_task(True), make_task(True), make_task(False)]
    result = compute_domain(tasks=tasks, minimum=2, mvd_tasks=[], mvd_status=False)
    assert result == "WIN"

def test_non_mvd_minimum_zero_returns_win():
    result = compute_domain(tasks=[], minimum=0, mvd_tasks=[], mvd_status=False)
    assert result == "WIN"

def test_non_mvd_empty_tasks_positive_minimum_returns_loss():
    result = compute_domain(tasks=[], minimum=1, mvd_tasks=[], mvd_status=False)
    assert result == "LOSS"

def test_negative_minimum_behaviour():
    # Function does not validate sign of minimum; negative minimum should be treated as any integer threshold
    result = compute_domain(tasks=[], minimum=-1, mvd_tasks=[], mvd_status=False)
    assert result == "WIN"

def test_mvd_tasks_ignored_when_mvd_status_false():
    # mvd_tasks should not affect non-MVD branch
    tasks = [make_task(True)]
    mvd_tasks = [make_task(False)]
    result = compute_domain(tasks=tasks, minimum=1, mvd_tasks=mvd_tasks, mvd_status=False)
    assert result == "WIN"

def test_tasks_missing_done_key_raises_keyerror_non_mvd():
    bad_tasks = [{"status": True}]
    with pytest.raises(KeyError):
        compute_domain(tasks=bad_tasks, minimum=1, mvd_tasks=[], mvd_status=False)

def test_mvd_tasks_missing_done_key_raises_keyerror_mvd():
    bad_mvd = [{"status": False}]
    with pytest.raises(KeyError):
        compute_domain(tasks=[make_task(True)], minimum=1, mvd_tasks=bad_mvd, mvd_status=True)
