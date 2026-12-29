from django.conf import settings
from django.db import models
from django.utils import timezone


class ReadingEvent(models.Model):
    """细粒度阅读行为事件：浏览/点击/收藏/评分/阅读进度/读完/跨类目跳转等。"""

    TYPE_CHOICES = [
        ("search", "搜索"),
        ("click", "点击列表"),
        ("view", "浏览详情"),
        ("favorite", "收藏"),
        ("unfavorite", "取消收藏"),
        ("rate", "评分"),
        ("read_start", "开始阅读"),
        ("read_progress", "阅读进度"),
        ("read_finish", "读完"),
        ("category_jump", "跨类目浏览"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="events")
    book = models.ForeignKey("library.Book", on_delete=models.CASCADE, null=True, blank=True, related_name="events")
    event_type = models.CharField("行为类型", max_length=20, choices=TYPE_CHOICES, db_index=True)
    duration_seconds = models.PositiveIntegerField("持续时间(秒)", default=0)
    progress = models.FloatField("阅读进度(%)", default=0.0)
    meta = models.JSONField("附加信息", default=dict, blank=True)
    created_at = models.DateTimeField("发生时间", default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "阅读行为事件"
        verbose_name_plural = "阅读行为事件"
        indexes = [
            models.Index(fields=["user", "event_type"]),
            models.Index(fields=["book", "event_type"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.user} {self.event_type} {self.book or ''}"


class Rating(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings")
    book = models.ForeignKey("library.Book", on_delete=models.CASCADE, related_name="ratings")
    score = models.PositiveSmallIntegerField("评分", default=5)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "book")]
        verbose_name = "评分"
        verbose_name_plural = "评分"

    def __str__(self):
        return f"{self.user} 对 {self.book} 评 {self.score} 分"


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")
    book = models.ForeignKey("library.Book", on_delete=models.CASCADE, related_name="favorites")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = [("user", "book")]
        ordering = ["-created_at"]
        verbose_name = "收藏"
        verbose_name_plural = "收藏"

    def __str__(self):
        return f"{self.user} 收藏 {self.book}"


class ReadingSession(models.Model):
    """一次阅读会话：记录阅读时长、进度与是否读完。"""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions")
    book = models.ForeignKey("library.Book", on_delete=models.CASCADE, related_name="sessions")
    started_at = models.DateTimeField(default=timezone.now)
    last_active = models.DateTimeField(default=timezone.now)
    duration_seconds = models.PositiveIntegerField("阅读时长(秒)", default=0)
    progress = models.FloatField("完成进度(%)", default=0.0)
    finished = models.BooleanField("已读完", default=False)

    class Meta:
        ordering = ["-last_active"]
        verbose_name = "阅读会话"
        verbose_name_plural = "阅读会话"
        indexes = [models.Index(fields=["user", "book"])]

    def __str__(self):
        return f"{self.user} 阅读 {self.book} {self.progress:.0f}%"
