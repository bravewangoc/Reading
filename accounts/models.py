from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """读者/管理员：角色字段区分两类用户，is_staff 控制后台访问。"""

    ROLE_READER = "reader"
    ROLE_ADMIN = "admin"
    ROLE_CHOICES = [(ROLE_READER, "读者"), (ROLE_ADMIN, "管理员")]

    role = models.CharField("角色", max_length=10, choices=ROLE_CHOICES, default=ROLE_READER)
    nickname = models.CharField("昵称", max_length=50, blank=True)
    preferred_categories = models.ManyToManyField(
        "library.Category", verbose_name="偏好分类", blank=True, related_name="users"
    )

    class Meta:
        verbose_name = "用户"
        verbose_name_plural = "用户"

    def display_name(self):
        return self.nickname or self.username

    def is_reader(self):
        return self.role == self.ROLE_READER and not self.is_staff
