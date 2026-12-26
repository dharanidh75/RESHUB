"""Calendar writes are serialized by owner, including cross-project collisions."""
from calendar import monthrange
from datetime import timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.repositories import calendar as repo
from app.core.errors import ServiceError
from app.repositories.folder import lock_folder
from app.db.transactions import transaction
from app.repositories.user import lock_active_owner


def utc(local, zone):
    aware = local.replace(tzinfo=ZoneInfo(zone))
    value = aware.astimezone(timezone.utc)
    if (value.astimezone(aware.tzinfo).replace(tzinfo=None) != local or
            aware.utcoffset() != aware.replace(fold=1).utcoffset()):
        raise ServiceError(422, "This local time is missing or ambiguous. Choose a different time.")
    return value.replace(tzinfo=None)


def stamp(value):
    return value.isoformat() + "Z" if value else None


def occurrence(body, i):
    date = body.start
    if body.repeat == "monthly":
        year, month = divmod(date.year * 12 + date.month - 1 + i, 12)
        date = date.replace(year=year, month=month+1, day=min(date.day, monthrange(year, month+1)[1]))
    else:
        date += timedelta(days=i * (7 if body.repeat == "weekly" else 1))
    return utc(date, body.zone)


def overlaps(intervals, start, end):
    return any(a < end and b > start for a, b in intervals)


def allocate(window, sizes, occupied):
    """Keep daily groups together when one group was planned per day."""
    duration = timedelta(minutes=window.minutes)
    free, loads = [], []
    for i in range(window.days):
        local = window.start + timedelta(days=i)
        begin = utc(local, window.zone)
        finish = utc(local + timedelta(minutes=window.window_minutes), window.zone)
        loads.append(sum((min(b, finish)-max(a, begin)).total_seconds()
                         for a, b in occupied if a < finish and b > begin))
        slots = []
        cursor = begin
        while cursor + duration <= finish:
            collision = next((b for a, b in occupied if a < cursor + duration and b > cursor), None)
            if collision:
                cursor = collision
            else:
                slots.append(cursor)
                cursor += duration
        free.append(slots)
    result = []
    for group, size in enumerate(sizes):
        for _ in range(size):
            choices = [group] if len(sizes) == window.days else range(window.days)
            day = min((j for j in choices if free[j]), key=lambda j: (loads[j], j), default=None)
            if day is None:
                raise ServiceError(409, "Not enough free time. Free a slot and retry, or choose a wider window.")
            result.append(free[day].pop(0))
            loads[day] += duration.total_seconds()
    return result if len(sizes) == window.days else sorted(result)


class CalendarService:
    def __init__(self, db, owner):
        self.db, self.owner = db, owner

    def events(self, start, end, folder_id=None, reminders=False):
        if not start.tzinfo or not end.tzinfo:
            raise ServiceError(422, "Use timestamps with a UTC offset.")
        start, end = (v.astimezone(timezone.utc).replace(tzinfo=None) for v in (start, end))
        if not reminders and not timedelta(0) < end-start <= timedelta(days=43):
            raise ServiceError(422, "Select up to 42 calendar days.")
        return [dict(id=r.id, text=r.text, completed=r.completed, folder_id=r.folder_id, project=r.name,
                     start=stamp(r.starts_at), end=stamp(r.deadline), zone=r.zone or "UTC",
                     kind=r.kind or "deadline", reminder=stamp(r.remind_at), recurring=bool(r.series))
                for r in repo.schedule_rows(self.db, self.owner, start, end, folder_id, reminders)]

    def _task(self, folder_id, task_id):
        if lock_active_owner(self.db, self.owner) is None or not lock_folder(self.db, self.owner, folder_id):
            raise ServiceError(404, "Project unavailable.")
        tasks = repo.locked_tasks(self.db, self.owner, folder_id, [task_id])
        if not tasks:
            raise ServiceError(404, "Task unavailable.")
        return tasks[0]

    def book(self, folder_id, task_id, body):
        starts = [occurrence(body, i) for i in range(body.count)]
        length = timedelta(minutes=body.minutes)
        with transaction(self.db):
            task = self._task(folder_id, task_id)
            if task.completed:
                raise ServiceError(409, "Reopen the task before scheduling.")
            existing = repo.slot(self.db, task_id)
            if existing and existing.series and body.count > 1:
                raise ServiceError(409, "This task already belongs to a series. Edit one occurrence at a time.")
            occupied = repo.busy(self.db, self.owner, starts[0], starts[-1]+length, task_id)
            if any(overlaps(occupied, start, start+length) for start in starts):
                raise ServiceError(409, "A time slot overlaps another task. Nothing was changed.")
            series = str(uuid4()) if body.count > 1 else (existing.series if existing else None)
            tasks = [task, *repo.copies(self.db, task, body.count-1)]
            for i, (item, start) in enumerate(zip(tasks, starts)):
                repo.write(self.db, item, start, body, body.kind, series, existing if i == 0 else None)
            return {"task_ids": [item.id for item in tasks]}

    def clear(self, folder_id, task_id):
        with transaction(self.db):
            task = self._task(folder_id, task_id)
            repo.remove_slot(self.db, task.id)
            task.deadline = None
            return {"id": task.id}

    def preview(self, window, sizes):
        start = utc(window.start, window.zone)
        end = utc(window.start + timedelta(days=window.days-1, minutes=window.window_minutes), window.zone)
        return allocate(window, sizes, repo.busy(self.db, self.owner, start, end))

    def schedule_plan(self, folder_id, receipts, window, starts):
        # PlanService already holds the owner and folder locks and controls the transaction.
        groups = [r["ids"] for r in receipts if r["tool"] == "tasks"]
        ids = [key for group in groups for key in group]
        rows = repo.locked_tasks(self.db, self.owner, folder_id, ids)
        if len(rows) != len(ids) or any(t.completed or t.deadline for t in rows):
            raise ServiceError(409, "Plan tasks changed. Check their dates and completion status.")
        length = timedelta(minutes=window.minutes)
        occupied = repo.busy(self.db, self.owner, starts[0], starts[-1] + length)
        if len(ids) != len(starts) or any(overlaps(occupied, t, t + length) for t in starts):
            raise ServiceError(409, "The approved times are no longer free. Free the slots and retry.")
        tasks = {row.id: row for row in rows}
        for key, value in zip(ids, starts):
            repo.write(self.db, tasks[key], value, window, "task")
        return ids
