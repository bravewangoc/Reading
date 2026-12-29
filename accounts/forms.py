from django import forms
from django.contrib.auth.forms import UserCreationForm

from library.models import Category
from .models import User


class RegisterForm(UserCreationForm):
    nickname = forms.CharField(label="昵称", max_length=50, required=False)
    email = forms.EmailField(label="邮箱", required=False)
    preferred_categories = forms.ModelMultipleChoiceField(
        label="感兴趣的阅读分类（可多选，用于冷启动推荐）",
        queryset=Category.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = User
        fields = ["username", "nickname", "email", "preferred_categories", "password1", "password2"]
        labels = {"username": "用户名"}

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.ROLE_READER
        user.nickname = self.cleaned_data.get("nickname", "")
        if commit:
            user.save()
            user.preferred_categories.set(self.cleaned_data.get("preferred_categories") or [])
        return user
