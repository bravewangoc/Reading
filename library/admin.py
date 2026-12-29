from django.contrib import admin

from .models import Book, BookChapter, Category, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class ChapterInline(admin.TabularInline):
    model = BookChapter
    extra = 1


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        "title", "author", "category", "rating_avg", "rating_count",
        "view_count", "favorite_count", "read_count", "finish_count",
    )
    list_filter = ("category", "source")
    search_fields = ("title", "author", "isbn", "description")
    filter_horizontal = ("tags",)
    inlines = [ChapterInline]


@admin.register(BookChapter)
class BookChapterAdmin(admin.ModelAdmin):
    list_display = ("book", "order", "title", "word_count")
