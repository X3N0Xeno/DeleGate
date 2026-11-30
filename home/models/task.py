from django.contrib.auth.models import User
from django.db import models

from .project import Project, Sprint, StageGate


class DelegationTask(models.Model):
    PRIORITY_CHOICES = [
        ('LOW', 'Low'),
        ('MED', 'Medium'),
        ('HIGH', 'High'),
        ('CRIT', 'Critical'),
    ]
    STATUS_CHOICES = [
        ('OPEN', 'Open in Pool'),
        ('CLAIMED', 'Claimed'),
        ('IN_PROGRESS', 'In Progress'),
        ('IN_REVIEW', 'In Review'),
        ('COMPLETED', 'Completed'),
    ]

    project = models.ForeignKey(Project, related_name='tasks', null=True, blank=True, on_delete=models.CASCADE)
    gate = models.ForeignKey(StageGate, related_name='tasks', null=True, blank=True, on_delete=models.CASCADE)
    sprint = models.ForeignKey(Sprint, related_name='tasks', null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, related_name='dispatched_tasks', on_delete=models.CASCADE, null=True, blank=True)
    claimed_by = models.ForeignKey(User, related_name='mined_tasks', null=True, blank=True, on_delete=models.SET_NULL)
    priority = models.CharField(max_length=4, choices=PRIORITY_CHOICES, default='MED')
    effort_points = models.PositiveIntegerField(default=3)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='OPEN')
    is_multiclaimable = models.BooleanField(default=False)
    progress_notes = models.TextField(blank=True)
    dissolved_count = models.PositiveIntegerField(default=0)
    is_blocked = models.BooleanField(default=False)
    blocker_note = models.CharField(max_length=255, blank=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    target_release_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    claimed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class TaskComment(models.Model):
    task = models.ForeignKey(DelegationTask, related_name='comments', on_delete=models.CASCADE)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Comment by {self.author.username} on {self.task.title}"


class TaskLink(models.Model):
    task = models.ForeignKey(DelegationTask, related_name='links', on_delete=models.CASCADE)
    url = models.URLField(max_length=1000)
    title = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return self.title or self.url

    @property
    def display_title(self):
        if self.title:
            return self.title
        cleaned = self.url.replace('https://', '').replace('http://', '')
        return cleaned[:40] + ('...' if len(cleaned) > 40 else '')