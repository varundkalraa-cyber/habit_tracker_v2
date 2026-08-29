import pytest

from datetime import date
from uuid import uuid4

from database.db import SessionLocal, engine
from database.base import Base

from models.users import User
from models.domains import Domain
from models.tasks import Task
from models.daily_logs import DailyLog
from models.domain_results import DomainResult

from logic.compute_day_result import compute_domain


Base.metadata.create_all(bind=engine)


def test_coding_domain_win_workflow():
    with SessionLocal() as session:

        # --------------------------------
        # 1. Create User
        # --------------------------------

        user = User(
            username=f"workflow_{uuid4().hex[:8]}",
            password_hash="fake_hash"
        )

        session.add(user)
        session.commit()
        session.refresh(user)

        # --------------------------------
        # 2. Create Domain
        # --------------------------------

        domain = Domain(
            domain_name=f"Coding_{uuid4().hex[:8]}",
            description="Workflow test domain",
            is_primary=False,
            user_id=user.user_id
        )

        session.add(domain)
        session.commit()
        session.refresh(domain)

        # --------------------------------
        # 3. Create Tasks
        # --------------------------------

        task1 = Task(
            description="Solve LeetCode problem",
            domain_id=domain.domain_id,
            user_id=user.user_id
        )

        task2 = Task(
            description="Build habit tracker",
            domain_id=domain.domain_id,
            user_id=user.user_id
        )

        task3 = Task(
            description="Read documentation",
            domain_id=domain.domain_id,
            user_id=user.user_id
        )

        session.add_all([task1, task2, task3])
        session.commit()

        # --------------------------------
        # 4. Create DailyLogs
        # --------------------------------

        today = date.today()

        log1 = DailyLog(
            task_id=task1.task_id,
            user_id=user.user_id,
            date=today,
            completed=True
        )

        log2 = DailyLog(
            task_id=task2.task_id,
            user_id=user.user_id,
            date=today,
            completed=True
        )

        log3 = DailyLog(
            task_id=task3.task_id,
            user_id=user.user_id,
            date=today,
            completed=False
        )

        session.add_all([log1, log2, log3])
        session.commit()

        # --------------------------------
        # 5. Prepare data for compute_domain()
        # --------------------------------

        tasks = [
            {"done": log1.completed},
            {"done": log2.completed},
            {"done": log3.completed}
        ]

        minimum = 2

        mvd_tasks = []

        mvd_status = False

        # --------------------------------
        # 6. Compute the domain result
        # --------------------------------

        result = compute_domain(
            tasks=tasks,
            minimum=minimum,
            mvd_tasks=mvd_tasks,
            mvd_status=mvd_status
        )

        # --------------------------------
        # 7. Verify business logic
        # --------------------------------

        assert result == "WIN"

        # --------------------------------
        # 8. Store DomainResult
        # --------------------------------

        domain_result = DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=today,
            status=result
        )

        session.add(domain_result)
        session.commit()

        # --------------------------------
        # 9. Read result back from DB
        # --------------------------------

        saved_result = session.get(
            DomainResult,
            (domain.domain_id, user.user_id, today)
        )

        assert saved_result is not None
        assert saved_result.status == "WIN"

        print("[PASS] Full WIN workflow")


def test_coding_domain_loss_workflow():
    with SessionLocal() as session:

        # 1. Create User
        user = User(
            username=f"workflow_loss_{uuid4().hex[:8]}",
            password_hash="fake_hash"
        )

        session.add(user)
        session.commit()
        session.refresh(user)

        # 2. Create Domain
        domain = Domain(
            domain_name=f"Coding_Loss_{uuid4().hex[:8]}",
            description="Workflow LOSS test",
            is_primary=False,
            user_id=user.user_id
        )

        session.add(domain)
        session.commit()
        session.refresh(domain)

        # 3. Create Tasks
        task1 = Task(
            description="Solve LeetCode problem",
            domain_id=domain.domain_id,
            user_id=user.user_id
        )

        task2 = Task(
            description="Build habit tracker",
            domain_id=domain.domain_id,
            user_id=user.user_id
        )

        task3 = Task(
            description="Read documentation",
            domain_id=domain.domain_id,
            user_id=user.user_id
        )

        session.add_all([task1, task2, task3])
        session.commit()

        # 4. Create DailyLogs
        today = date.today()

        log1 = DailyLog(
            task_id=task1.task_id,
            user_id=user.user_id,
            date=today,
            completed=True
        )

        log2 = DailyLog(
            task_id=task2.task_id,
            user_id=user.user_id,
            date=today,
            completed=False
        )

        log3 = DailyLog(
            task_id=task3.task_id,
            user_id=user.user_id,
            date=today,
            completed=False
        )

        session.add_all([log1, log2, log3])
        session.commit()

        # 5. Prepare input for compute_domain()
        tasks = [
            {"done": log1.completed},
            {"done": log2.completed},
            {"done": log3.completed}
        ]

        minimum = 2
        mvd_tasks = []
        mvd_status = False

        # 6. Compute result
        result = compute_domain(
            tasks=tasks,
            minimum=minimum,
            mvd_tasks=mvd_tasks,
            mvd_status=mvd_status
        )

        # 7. Verify business logic
        assert result == "LOSS"

        # 8. Save result
        domain_result = DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=today,
            status=result
        )

        session.add(domain_result)
        session.commit()

        # 9. Read result back
        saved_result = session.get(
            DomainResult,
            (domain.domain_id, user.user_id, today)
        )

        assert saved_result is not None
        assert saved_result.status == "LOSS"

        print("[PASS] Full LOSS workflow")


def test_mvd_workflow():
    with SessionLocal() as session:

        user = User(
            username=f"workflow_mvd_{uuid4().hex[:8]}",
            password_hash="fake_hash"
        )
        session.add(user)
        session.commit()
        session.refresh(user)

        domain = Domain(
            domain_name=f"MVD_{uuid4().hex[:8]}",
            description="MVD workflow test",
            is_primary=False,
            user_id=user.user_id
        )
        session.add(domain)
        session.commit()
        session.refresh(domain)

        # Two tasks that count for MVD
        task1 = Task(
            description="MVD task 1",
            domain_id=domain.domain_id,
            user_id=user.user_id,
            is_mvd=True
        )

        task2 = Task(
            description="MVD task 2",
            domain_id=domain.domain_id,
            user_id=user.user_id,
            is_mvd=True
        )

        # One normal task
        task3 = Task(
            description="Normal task",
            domain_id=domain.domain_id,
            user_id=user.user_id,
            is_mvd=False
        )

        session.add_all([task1, task2, task3])
        session.commit()

        today = date.today()

        log1 = DailyLog(
            task_id=task1.task_id,
            user_id=user.user_id,
            date=today,
            completed=True
        )

        log2 = DailyLog(
            task_id=task2.task_id,
            user_id=user.user_id,
            date=today,
            completed=True
        )

        log3 = DailyLog(
            task_id=task3.task_id,
            user_id=user.user_id,
            date=today,
            completed=False
        )

        session.add_all([log1, log2, log3])
        session.commit()

        tasks = [
            {"done": log1.completed},
            {"done": log2.completed},
            {"done": log3.completed}
        ]

        mvd_tasks = [
            {"done": log1.completed},
            {"done": log2.completed}
        ]

        result = compute_domain(
            tasks=tasks,
            minimum=2,
            mvd_tasks=mvd_tasks,
            mvd_status=True
        )

        assert result == "MVD"

        domain_result = DomainResult(
            domain_id=domain.domain_id,
            user_id=user.user_id,
            date=today,
            status=result
        )

        session.add(domain_result)
        session.commit()

        saved_result = session.get(
            DomainResult,
            (domain.domain_id, user.user_id, today)
        )

        assert saved_result is not None
        assert saved_result.status == "MVD"

        print("[PASS] Full MVD workflow")


def test_mvd_failure_workflow():
    with SessionLocal() as session:

        mvd_tasks = [
            {"done": True},
            {"done": False}
        ]

        result = compute_domain(
            tasks=[],
            minimum=2,
            mvd_tasks=mvd_tasks,
            mvd_status=True
        )

        assert result == "LOSS"

        print("[PASS] MVD with missed MVD task  → LOSS")


def test_mvd_without_mvd_tasks():
    with pytest.raises(ValueError):
        compute_domain(
            tasks=[],
            minimum=2,
            mvd_tasks=[],
            mvd_status=True
        )

    print("[PASS] MVD enabled without MVD tasks rejected")