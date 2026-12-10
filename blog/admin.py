from __future__ import annotations

from django import forms
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from .models import AuthorProfile, Category, MediaAsset, Post, PostView, SiteSettings, Tag
from .widgets import RichArticleWidget


class PostAdminForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = "__all__"
        widgets = {
            "content": RichArticleWidget(),
        }


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ("site_name", "brand_tag", "posts_per_page")

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()


@admin.register(AuthorProfile)
class AuthorProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user")
    search_fields = ("display_name", "user__username")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    list_editable = ("order",)
    search_fields = ("name", "slug")


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")


@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ("title", "asset_type", "file", "width", "height", "created_at")
    list_filter = ("asset_type",)
    search_fields = ("title", "alt_text")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    form = PostAdminForm
    list_display = (
        "title",
        "category",
        "status_badge",
        "unique_viewers_col",
        "readers_col",
        "total_views_col",
        "is_featured",
        "is_editor_pick",
        "published_at",
        "studio_link",
    )
    list_filter = ("status", "category", "is_featured", "is_editor_pick", "author")
    search_fields = ("title", "subtitle", "content")
    filter_horizontal = ("tags",)
    date_hierarchy = "published_at"
    readonly_fields = (
        "view_count",
        "unique_view_count",
        "read_count",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Article details",
            {
                "fields": (
                    "title",
                    "slug",
                    "subtitle",
                    "category",
                    "tags",
                    "author",
                    "status",
                    "published_at",
                    "reading_time_minutes",
                )
            },
        ),
        (
            "Cover image",
            {
                "fields": (
                    "cover_image",
                    "cover_static_fallback",
                    "cover_alt",
                    "cover_caption",
                )
            },
        ),
        (
            "Article content",
            {"fields": ("content",)},
        ),
        (
            "Placement & SEO",
            {
                "classes": ("collapse",),
                "fields": (
                    "is_featured",
                    "is_editor_pick",
                    "meta_title",
                    "meta_description",
                    "canonical_url",
                ),
            },
        ),
        (
            "Analytics",
            {
                "fields": (
                    "unique_view_count",
                    "read_count",
                    "view_count",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )

    @admin.display(description="Status")
    def status_badge(self, obj: Post) -> str:
        if obj.status == Post.STATUS_PUBLISHED:
            return mark_safe(
                '<span style="color:#10b981;font-weight:700;">Published</span>'
            )
        return mark_safe(
            '<span style="color:#d97706;font-weight:700;">Draft</span>'
        )

    @admin.display(description="Unique viewers", ordering="unique_view_count")
    def unique_viewers_col(self, obj: Post) -> str:
        return format_html("<strong>{}</strong>", obj.unique_view_count)

    @admin.display(description="Full reads", ordering="read_count")
    def readers_col(self, obj: Post) -> str:
        return format_html(
            '<span style="color:#10b981;font-weight:700;">{} ({}%)</span>',
            obj.read_count,
            obj.read_rate_percent,
        )

    @admin.display(description="Total views", ordering="view_count")
    def total_views_col(self, obj: Post) -> int:
        return obj.view_count

    @admin.display(description="Studio")
    def studio_link(self, obj: Post) -> str:
        url = reverse("blog:dashboard_post_edit", kwargs={"pk": obj.pk})
        return format_html('<a href="{}">Edit in Studio</a>', url)


@admin.register(PostView)
class PostViewAdmin(admin.ModelAdmin):
    list_display = (
        "post",
        "ip_address",
        "hit_count",
        "has_read",
        "max_scroll_percent",
        "last_viewed_at",
    )
    list_filter = ("has_read", "post")
    readonly_fields = (
        "post",
        "visitor_key",
        "ip_address",
        "user_agent",
        "hit_count",
        "has_read",
        "max_scroll_percent",
        "first_viewed_at",
        "last_viewed_at",
        "read_at",
    )

    def has_add_permission(self, request):
        return False
