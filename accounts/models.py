from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        AUDITOR = "auditor", "Auditor"
        TECHNICIAN = "technician", "Technician"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TECHNICIAN,
    )
    token_version = models.PositiveIntegerField(default=1)
    is_demo = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if self.is_superuser and not self.role:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def bump_token_version(self):
        self.token_version += 1
        self.save(update_fields=["token_version"])

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
