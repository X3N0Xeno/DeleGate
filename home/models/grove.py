from django.contrib.auth.models import User
from django.db import models


class Grove(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_groves')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class GroveMembership(models.Model):
    ROLE_ADMIN = 'ADMIN'
    ROLE_MEMBER = 'MEMBER'
    ROLE_CHOICES = [
        (ROLE_ADMIN, 'Grove Admin'),
        (ROLE_MEMBER, 'Member'),
    ]

    grove = models.ForeignKey(Grove, on_delete=models.CASCADE, related_name='memberships')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='grove_memberships')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_MEMBER)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['grove__name', 'user__username']
        constraints = [
            models.UniqueConstraint(fields=['grove', 'user'], name='unique_grove_member'),
        ]

    def __str__(self):
        return f"{self.user.username} @ {self.grove.name} ({self.role})"