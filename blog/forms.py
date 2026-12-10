from __future__ import annotations

from django import forms
from django.utils.text import slugify

from .models import AuthorProfile, Category, Post, Tag
from .widgets import RichArticleWidget


class PostEditorForm(forms.ModelForm):
    tags_input = forms.CharField(
        label="برچسب‌ها (با ویرگول جدا کنید)",
        required=False,
        help_text="مثال: سئو_فنی، HTML5، جنگو",
        widget=forms.TextInput(
            attrs={"placeholder": "مثال: سئو_فنی، HTML5، تم_دارک"}
        ),
    )

    class Meta:
        model = Post
        fields = [
            "title",
            "slug",
            "subtitle",
            "category",
            "author",
            "cover_image",
            "cover_alt",
            "cover_caption",
            "content",
            "reading_time_minutes",
            "meta_title",
            "meta_description",
            "canonical_url",
            "status",
            "is_featured",
            "is_editor_pick",
        ]
        labels = {
            "title": "عنوان مقاله",
            "slug": "نامک (URL)",
            "subtitle": "خلاصه / لید مقاله",
            "category": "موضوع",
            "author": "نویسنده",
            "cover_image": "تصویر شاخص (آپلود)",
            "cover_alt": "متن جایگزین تصویر (Alt)",
            "cover_caption": "زیرنویس تصویر شاخص",
            "content": "محتوای کامل مقاله (Markdown + بلوک‌های غنی)",
            "reading_time_minutes": "زمان مطالعه (دقیقه)",
            "meta_title": "عنوان متا (SEO Title)",
            "meta_description": "توضیحات متا (Meta Description)",
            "canonical_url": "آدرس Canonical سفارشی",
            "status": "وضعیت انتشار",
            "is_featured": "مقاله ویژه بالای صفحه (Spotlight)",
            "is_editor_pick": "برگزیده سردبیر (ستون کناری)",
        }
        help_texts = {
            "reading_time_minutes": "اگر صفر باشد به صورت خودکار از روی متن محاسبه می‌شود.",
        }
        widgets = {
            "title": forms.TextInput(
                attrs={"placeholder": "عنوان جذاب و سئو شده مقاله..."}
            ),
            "slug": forms.TextInput(
                attrs={"placeholder": "خالی بگذارید تا خودکار از عنوان ساخته شود", "dir": "ltr"}
            ),
            "subtitle": forms.Textarea(
                attrs={"rows": 3, "placeholder": "خلاصه دو سطری یا لید مقاله..."}
            ),
            "cover_alt": forms.TextInput(
                attrs={"placeholder": "توضیح تصویر شاخص برای موتورهای جستجو (Alt)"}
            ),
            "cover_caption": forms.TextInput(
                attrs={"placeholder": "زیرنویس زیر تصویر شاخص (اختیاری)"}
            ),
            "content": RichArticleWidget(),
            "meta_title": forms.TextInput(
                attrs={"placeholder": "عنوان متا (اگر خالی باشد عنوان مقاله استفاده می‌شود)"}
            ),
            "meta_description": forms.Textarea(
                attrs={"rows": 2, "placeholder": "توضیحات متا (حداکثر ۱۶۰ کاراکتر توصیه می‌شود)"}
            ),
            "canonical_url": forms.URLInput(
                attrs={"placeholder": "https://example.com/post/... (اختیاری)", "dir": "ltr"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [
            (Post.STATUS_DRAFT, "پیش‌نویس"),
            (Post.STATUS_PUBLISHED, "منتشر شده"),
        ]
        if self.instance and self.instance.pk:
            self.fields["tags_input"].initial = "، ".join(
                self.instance.tags.values_list("name", flat=True)
            )
        if not self.fields["author"].queryset.exists():
            AuthorProfile.objects.get_or_create(display_name="مسعود رضایی")
            self.fields["author"].queryset = AuthorProfile.objects.all()
        if not self.initial.get("author") and self.fields["author"].queryset.exists():
            self.initial["author"] = self.fields["author"].queryset.first()

    def save(self, commit: bool = True) -> Post:
        post = super().save(commit=commit)
        if commit:
            raw_tags = self.cleaned_data.get("tags_input", "")
            names = [
                t.strip().lstrip("#")
                for t in raw_tags.replace("،", ",").split(",")
                if t.strip().lstrip("#")
            ]
            tag_objs = []
            for name in names:
                slug = slugify(name, allow_unicode=True) or name
                tag, _ = Tag.objects.get_or_create(
                    slug=slug, defaults={"name": name}
                )
                tag_objs.append(tag)
            post.tags.set(tag_objs)
        return post


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug", "description", "order"]
        labels = {
            "name": "نام موضوع",
            "slug": "نامک (Slug)",
            "description": "توضیحات موضوع",
            "order": "ترتیب نمایش",
        }
        widgets = {
            "slug": forms.TextInput(attrs={"dir": "ltr"}),
            "description": forms.Textarea(attrs={"rows": 2}),
        }
