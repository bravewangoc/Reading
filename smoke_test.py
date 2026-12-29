# -*- coding: utf-8 -*-
"""页面冒烟测试：用 Django test client 请求主要页面，检查状态码与模板错误。"""
import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()

from django.test import Client
from django.contrib.auth import get_user_model
from library.models import Book
from behavior.models import ReadingSession

User = get_user_model()
client = Client()

def check(url, expect=200, note=""):
    r = client.get(url)
    ok = r.status_code == expect
    print(("OK  " if ok else "FAIL"), r.status_code, url, note)
    if not ok:
        print(r.content[:800].decode("utf-8", "ignore"))
    return ok

book = Book.objects.first()
reader = User.objects.filter(username="wangyong").first()
admin = User.objects.filter(username="admin").first()

all_ok = True
# 匿名
all_ok &= check("/", note="首页(匿名)")
all_ok &= check("/books/", note="图书库")
all_ok &= check(f"/books/{book.id}/", note="图书详情(匿名)")
all_ok &= check(f"/books/{book.id}/read/", note="阅读页(匿名)")
all_ok &= check("/books/?q=历史", note="搜索")
all_ok &= check("/books/?category=cat0", note="分类筛选")
all_ok &= check("/accounts/login/", note="登录页")
all_ok &= check("/accounts/register/", note="注册页")
all_ok &= check("/accounts/profile/", expect=302, note="个人中心未登录跳转")
all_ok &= check("/shelf/", expect=302, note="书架未登录跳转")
all_ok &= check("/recommendations/", expect=302, note="推荐未登录跳转")
all_ok &= check("/analytics/", expect=302, note="数据分析未登录跳转")

# 读者登录
assert client.login(username="wangyong", password="123456"), "reader login failed"
all_ok &= check("/", note="首页(读者)")
all_ok &= check("/recommendations/", note="推荐页")
all_ok &= check("/shelf/", note="书架")
all_ok &= check("/accounts/profile/", note="个人中心")
all_ok &= check(f"/books/{book.id}/", note="图书详情(读者)")
all_ok &= check("/analytics/", expect=403, note="读者访问数据分析被拒绝")
if not book.chapters.exists():
    print("WARN book has no chapters")

# 行为 API
r = client.post("/api/reading/progress/", data='{"book_id": %d, "progress": 50, "duration_seconds": 30}' % book.id,
                content_type="application/json")
print(("OK  " if r.status_code == 200 else "FAIL"), r.status_code, "POST /api/reading/progress/", r.content[:120].decode("utf-8", "ignore"))
all_ok &= r.status_code == 200

# 管理员登录
client.logout()
assert client.login(username="admin", password="admin123456"), "admin login failed"
all_ok &= check("/analytics/", note="数据分析(管理员)")
all_ok &= check("/analytics/api/overview/", note="分析 API")
all_ok &= check("/analytics/api/clusters/", note="聚类 API")
all_ok &= check("/admin/", note="Django Admin")

print("ALL OK" if all_ok else "SOME FAILED")
sys.exit(0 if all_ok else 1)
