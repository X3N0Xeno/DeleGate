from django.contrib.auth.models import User
from django.db import models

from .grove import Grove


class Project(models.Model):
    grove = models.ForeignKey(
        Grove,
        on_delete=models.CASCADE,
        related_name='projects',
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='owned_projects')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    @property
    def overall_progress(self):
        if hasattr(self, '_overall_progress'):
            return self._overall_progress
        total = self.tasks.count()
        if total == 0:
            return 0
        completed = self.tasks.filter(status='COMPLETED').count()
        return int(round((completed / total) * 100))

    @property
    def total_effort(self):
        return sum(self.tasks.values_list('effort_points', flat=True))

    @property
    def completed_effort(self):
        return sum(self.tasks.filter(status='COMPLETED').values_list('effort_points', flat=True))


class ProjectMembership(models.Model):
    ROLE_MANAGER = 'MANAGER'
    ROLE_MEMBER = 'MEMBER'
    ROLE_CHOICES = [
        (ROLE_MANAGER, 'Project Manager'),
        (ROLE_MEMBER, 'Member'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='project_memberships')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_MEMBER)
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_project_memberships',
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['project__name', 'user__username']
        constraints = [
            models.UniqueConstraint(fields=['project', 'user'], name='unique_project_member'),
        ]

    def __str__(self):
        return f"{self.user.username} -> {self.project.name} ({self.role})"


class StageGate(models.Model):
    project = models.ForeignKey(Project, related_name='gates', on_delete=models.CASCADE)
    order = models.PositiveIntegerField(default=1)
    name = models.CharField(max_length=150)
    exit_criteria = models.CharField(max_length=255, blank=True)
    is_unlocked = models.BooleanField(default=False)
    is_passed = models.BooleanField(default=False)
    unlocked_at = models.DateTimeField(null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.project.name} - Gate {self.order}: {self.name}"

    @property
    def total_tasks(self):
        for attr in ('_total_tasks', 'total_tasks_count'):
            if hasattr(self, attr):
                return getattr(self, attr)
        return self.tasks.count()

    @property
    def completed_tasks(self):
        for attr in ('_completed_tasks', 'completed_tasks_count'):
            if hasattr(self, attr):
                return getattr(self, attr)
        return self.tasks.filter(status='COMPLETED').count()

    @property
    def progress_percent(self):
        total = self.total_tasks
        return 0 if total == 0 else int(round((self.completed_tasks / total) * 100))

    @property
    def ready_to_pass(self):
        return self.total_tasks > 0 and self.completed_tasks == self.total_tasks

    @property
    def queued_effort(self):
        return sum(self.tasks.values_list('effort_points', flat=True))


class Sprint(models.Model):
    project = models.ForeignKey(Project, related_name='sprints', on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    goal = models.CharField(max_length=255, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_active', 'start_date', 'name']

    def __str__(self):
        return f"{self.project.name} - {self.name}"

    @property
    def total_points(self):
        return sum(self.tasks.values_list('effort_points', flat=True))

    @property
    def completed_points(self):
        return sum(self.tasks.filter(status='COMPLETED').values_list('effort_points', flat=True))

    @property
    def progress_percent(self):
        total = self.total_points
        return 0 if total == 0 else int(round((self.completed_points / total) * 100))