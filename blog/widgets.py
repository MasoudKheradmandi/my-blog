from __future__ import annotations

from django import forms
from django.urls import reverse


class RichArticleWidget(forms.Textarea):
    """Textarea enhanced with an editorial toolbar, media uploader, and live preview."""

    template_name = "blog/widgets/rich_article_widget.html"

    class Media:
        css = {
            "all": ("css/editor.css",),
        }
        js = ("js/editor.js",)

    def __init__(self, attrs=None):
        default_attrs = {
            "rows": 22,
            "class": "rich-editor-textarea",
            "dir": "auto",
            "placeholder": "متن مقاله را بنویسید یا از دکمه‌های نوار ابزار برای افزودن کد، باکس نکته، گالری، ویدیو، جدول و پرسش‌وپاسخ استفاده کنید...",
        }
        if attrs:
            default_attrs.update(attrs)
        super().__init__(attrs=default_attrs)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["preview_url"] = reverse("blog:api_preview")
        context["upload_url"] = reverse("blog:api_upload_media")
        return context
