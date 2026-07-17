from django.db import models


class AppUser(models.Model):
    """Maps to the MySQL 'user' table (distinct from django.contrib.auth's auth_user)."""

    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField(max_length=254, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "user"
        ordering = ["id"]

    def __str__(self):
        return self.username
