from django.conf import settings
from django.db import models


class RecommendationLog(models.Model):
    """推荐曝光日志：用于追踪推荐算法配比与后续反馈分析。"""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rec_logs")
    book = models.ForeignKey("library.Book", on_delete=models.CASCADE, related_name="rec_logs")
    algorithm = models.CharField(max_length=24, default="hybrid")
    score = models.FloatField(default=0.0)
    reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "推荐日志"
        verbose_name_plural = "推荐日志"
