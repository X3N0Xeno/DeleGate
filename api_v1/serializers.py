def serialize_user(user):
    return {
        'id': user.pk,
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'full_name': user.get_full_name() or user.username,
        'email': user.email,
    }


def serialize_gate(gate):
    if gate is None:
        return None
    return {
        'id': gate.pk,
        'order': gate.order,
        'name': gate.name,
        'is_unlocked': gate.is_unlocked,
        'is_passed': gate.is_passed,
        'target_date': gate.target_date.isoformat() if gate.target_date else None,
    }


def serialize_task(task, *, include_counts=False, include_details=False):
    data = {
        'id': task.pk,
        'project_id': task.project_id,
        'gate': serialize_gate(task.gate),
        'sprint_id': task.sprint_id,
        'title': task.title,
        'description': task.description,
        'priority': task.priority,
        'effort_points': task.effort_points,
        'status': task.status,
        'is_multiclaimable': task.is_multiclaimable,
        'is_blocked': task.is_blocked,
        'blocker_note': task.blocker_note,
        'progress_notes': task.progress_notes,
        'created_by': serialize_user(task.created_by) if task.created_by else None,
        'claimed_by': serialize_user(task.claimed_by) if task.claimed_by else None,
        'start_date': task.start_date.isoformat() if task.start_date else None,
        'due_date': task.due_date.isoformat() if task.due_date else None,
        'target_release_date': (
            task.target_release_date.isoformat()
            if task.target_release_date
            else None
        ),
        'created_at': task.created_at.isoformat(),
        'claimed_at': task.claimed_at.isoformat() if task.claimed_at else None,
    }
    if include_counts or include_details:
        links = list(task.links.all())
        comments = list(task.comments.all())
        data['link_count'] = len(links)
        data['comment_count'] = len(comments)
        if include_details:
            data['links'] = [
                {
                    'id': link.pk,
                    'url': link.url,
                    'title': link.display_title,
                }
                for link in links
            ]
            data['comments'] = [
                {
                    'id': comment.pk,
                    'author': serialize_user(comment.author),
                    'body': comment.body,
                    'created_at': comment.created_at.isoformat(),
                }
                for comment in comments
            ]
    return data
