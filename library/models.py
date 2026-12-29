from django.db import models


class Category(models.Model):
    name = models.CharField("分类名称", max_length=30, unique=True)
    slug = models.SlugField("标识", max_length=40, unique=True)
    description = models.CharField("简介", max_length=200, blank=True)
    sort_order = models.IntegerField("排序", default=0)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "图书分类"
        verbose_name_plural = "图书分类"

    def __str__(self):
        return self.name


class Tag(models.Model):
    name = models.CharField("标签", max_length=30, unique=True)
    slug = models.SlugField("标识", max_length=40, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "标签"
        verbose_name_plural = "标签"

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField("书名", max_length=120)
    author = models.CharField("作者", max_length=80)
    publisher = models.CharField("出版社", max_length=80, blank=True)
    publish_year = models.IntegerField("出版年", null=True, blank=True)
    isbn = models.CharField("ISBN", max_length=32, blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, verbose_name="分类", related_name="books"
    )
    tags = models.ManyToManyField(Tag, verbose_name="标签", blank=True, related_name="books")
    description = models.TextField("简介", blank=True)
    pages = models.IntegerField("页数", default=200)
    source = models.CharField("数据来源", max_length=30, default="seed")
    rating_avg = models.FloatField("平均评分", default=0.0)
    rating_count = models.IntegerField("评分人数", default=0)
    view_count = models.IntegerField("浏览数", default=0)
    click_count = models.IntegerField("点击数", default=0)
    favorite_count = models.IntegerField("收藏数", default=0)
    read_count = models.IntegerField("阅读人数", default=0)
    finish_count = models.IntegerField("读完次数", default=0)
    created_at = models.DateTimeField("入库时间", auto_now_add=True)

    class Meta:
        ordering = ["-favorite_count", "-view_count", "id"]
        verbose_name = "图书资源"
        verbose_name_plural = "图书资源"
        indexes = [
            models.Index(fields=["category"]),
            models.Index(fields=["-read_count"]),
            models.Index(fields=["-favorite_count"]),
        ]

    def __str__(self):
        return f"《{self.title}》"

    def popularity(self):
        return self.view_count * 0.2 + self.click_count * 0.3 + self.favorite_count * 2.0 + self.finish_count * 3.0

    def stars(self):
        return round(self.rating_avg, 1)


class BookChapter(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="chapters")
    order = models.IntegerField("章序", default=1)
    title = models.CharField("章节标题", max_length=100)
    content = models.TextField("正文")
    word_count = models.IntegerField("字数", default=0)

    class Meta:
        ordering = ["order"]
        unique_together = [("book", "order")]
        verbose_name = "章节"
        verbose_name_plural = "章节"

    def __str__(self):
        return f"{self.book.title} 第{self.order}章"

    def save(self, *args, **kwargs):
        self.word_count = len(self.content)
        super().save(*args, **kwargs)
