import calendar
from datetime import timedelta

from django.utils import timezone

from home.models import DelegationTask


def get_work_views_context(project, current_view, request):
    if not project:
        return {}
    today = timezone.localdate()

    all_tasks = list(
        DelegationTask.objects.filter(project=project)
        .select_related('gate', 'project', 'claimed_by', 'created_by', 'sprint')
        .prefetch_related('links', 'comments__author')
        .order_by('gate__order', '-priority', 'created_at')
    )

    kanban_cols = [
        {'status': 'OPEN', 'label': 'Open Pool', 'color': 'var(--neon-cyan, #06b6d4)', 'tasks': []},
        {'status': 'CLAIMED', 'label': 'Claimed', 'color': 'var(--neon-gold, #f59e0b)', 'tasks': []},
        {'status': 'IN_PROGRESS', 'label': 'In Progress', 'color': 'var(--neon-amber, #f97316)', 'tasks': []},
        {'status': 'IN_REVIEW', 'label': 'In Review', 'color': 'var(--neon-purple, #a855f7)', 'tasks': []},
        {'status': 'COMPLETED', 'label': 'Completed', 'color': 'var(--neon-green, #10b981)', 'tasks': []},
    ]
    col_map = {col['status']: col for col in kanban_cols}
    for t in all_tasks:
        if t.status in col_map:
            col_map[t.status]['tasks'].append(t)

    for col in kanban_cols:
        col['count'] = len(col['tasks'])
        col['points'] = sum(t.effort_points for t in col['tasks'])

    sprints = list(project.sprints.all().prefetch_related('tasks'))
    active_sprint = next((s for s in sprints if s.is_active), None)
    upcoming_sprints = [s for s in sprints if not s.is_active]

    active_sprint_tasks = [t for t in all_tasks if t.sprint_id == (active_sprint.id if active_sprint else None)]
    backlog_tasks = [t for t in all_tasks if t.sprint_id is None]

    active_sprint_total_pts = sum(t.effort_points for t in active_sprint_tasks)
    active_sprint_completed_pts = sum(t.effort_points for t in active_sprint_tasks if t.status == 'COMPLETED')
    active_sprint_progress = (
        int(round((active_sprint_completed_pts / active_sprint_total_pts) * 100))
        if active_sprint_total_pts > 0 else 0
    )
    backlog_total_pts = sum(t.effort_points for t in backlog_tasks)

    timeline_start = today - timedelta(days=7)
    timeline_end = today + timedelta(days=21)
    total_days = max(1, (timeline_end - timeline_start).days)

    today_offset_days = (today - timeline_start).days
    today_percent = max(0.0, min(100.0, (today_offset_days / total_days) * 100))

    timeline_days = []
    curr = timeline_start
    while curr <= timeline_end:
        timeline_days.append({
            'date': curr,
            'day_num': curr.day,
            'day_name': curr.strftime('%a'),
            'month_name': curr.strftime('%b'),
            'is_today': curr == today,
            'is_weekend': curr.weekday() in (5, 6),
        })
        curr += timedelta(days=1)

    timeline_gates = []
    for g in project.gates.all().order_by('order'):
        t_date = g.target_date or (today + timedelta(days=g.order * 6))
        offset = (t_date - timeline_start).days
        pos_percent = max(1.0, min(96.0, (offset / total_days) * 100))
        timeline_gates.append({'gate': g, 'date': t_date, 'percent': round(pos_percent, 1)})

    timeline_sprints = []
    for s in sprints:
        s_start = s.start_date or today
        s_end = s.end_date or (s_start + timedelta(days=14))
        left_pct = max(0.0, min(100.0, ((s_start - timeline_start).days / total_days) * 100))
        right_pct = max(0.0, min(100.0, ((s_end - timeline_start).days / total_days) * 100))
        timeline_sprints.append({
            'sprint': s,
            'left': round(left_pct, 1),
            'width': round(max(4.0, right_pct - left_pct), 1),
        })

    progress_map = {'COMPLETED': 100, 'IN_REVIEW': 80, 'IN_PROGRESS': 50, 'CLAIMED': 25}
    timeline_tasks = []
    for t in all_tasks:
        t_start = t.start_date or t.created_at.date()
        t_end = t.target_release_date or t.due_date or (t_start + timedelta(days=3))
        if t_end < t_start:
            t_end = t_start + timedelta(days=1)
        left_pct = max(0.0, min(95.0, ((t_start - timeline_start).days / total_days) * 100))
        right_pct = max(left_pct + 4.0, min(100.0, ((t_end - timeline_start).days / total_days) * 100))
        timeline_tasks.append({
            'task': t,
            'start_date': t_start,
            'end_date': t_end,
            'left': round(left_pct, 1),
            'width': round(max(4.0, right_pct - left_pct), 1),
            'progress': progress_map.get(t.status, 0),
        })

    cal = calendar.Calendar(firstweekday=6)
    month_days = cal.monthdatescalendar(today.year, today.month)
    tasks_by_date = {}
    for t in all_tasks:
        d = t.due_date or t.target_release_date
        if d:
            tasks_by_date.setdefault(d, []).append(t)

    calendar_weeks = [
        [
            {
                'date': d,
                'day': d.day,
                'is_current_month': (d.month == today.month),
                'is_today': (d == today),
                'tasks': tasks_by_date.get(d, []),
            }
            for d in week
        ]
        for week in month_days
    ]

    return {
        'current_view': current_view,
        'kanban_cols': kanban_cols,
        'sprints': sprints,
        'active_sprint': active_sprint,
        'upcoming_sprints': upcoming_sprints,
        'active_sprint_tasks': active_sprint_tasks,
        'backlog_tasks': backlog_tasks,
        'active_sprint_total_pts': active_sprint_total_pts,
        'active_sprint_completed_pts': active_sprint_completed_pts,
        'active_sprint_progress': active_sprint_progress,
        'backlog_total_pts': backlog_total_pts,
        'timeline_days': timeline_days,
        'timeline_gates': timeline_gates,
        'timeline_sprints': timeline_sprints,
        'timeline_tasks': timeline_tasks,
        'today_percent': round(today_percent, 1),
        'calendar_weeks': calendar_weeks,
        'current_month_name': today.strftime('%B %Y'),
        'all_tasks': all_tasks,
    }