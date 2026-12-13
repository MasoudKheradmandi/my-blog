from __future__ import annotations

import os
import re
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError

from .rendering import estimate_reading_time, render_article_content

User = get_user_model()

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".webm", ".ogg", ".ogv"}


def validate_image_or_svg(file_obj) -> None:
    """Validate uploaded image files including SVG and raster formats."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            "فرمت تصویر معتبر نیست. فرمت‌های مجاز: PNG، JPG، WebP، GIF یا SVG."
        )
    if ext == ".svg":
        pos = file_obj.tell() if hasattr(file_obj, "tell") else None
        try:
            chunk = file_obj.read(4096)
            text = chunk.decode("utf-8", errors="ignore").lower()
            if "<svg" not in text:
                raise ValidationError("فایل SVG معتبر نیست.")
        finally:
            if pos is not None and hasattr(file_obj, "seek"):
                file_obj.seek(pos)
    else:
        pos = file_obj.tell() if hasattr(file_obj, "tell") else None
        try:
            img = Image.open(file_obj)
            img.verify()
        except (UnidentifiedImageError, OSError):
            raise ValidationError("فایل تصویر خراب یا نامعتبر است.")
        finally:
            if pos is not None and hasattr(file_obj, "seek"):
                file_obj.seek(pos)


def _extract_image_dimensions(file_field) -> tuple[int, int]:
    """Return (width, height) for raster images or SVG files; fallback (1200, 750)."""
    if not file_field:
        return 1200, 750
    was_closed = getattr(file_field, "closed", True)
    pos = None
    try:
        ext = Path(file_field.name).suffix.lower()
        if was_closed:
            f = file_field.open("rb")
        else:
            f = file_field
            if hasattr(f, "tell"):
                pos = f.tell()
            if hasattr(f, "seek"):
                f.seek(0)
        if ext == ".svg":
            head = f.read(2048).decode("utf-8", errors="ignore")
            vb = re.search(r'viewBox=["\']\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)', head)
            if vb:
                return max(1, int(float(vb.group(1)))), max(1, int(float(vb.group(2))))
            return 1200, 750
        with Image.open(f) as img:
            return img.size
    except Exception:
        return 1200, 750
    finally:
        if was_closed:
            if hasattr(file_field, "close"):
                file_field.close()
        elif pos is not None and hasattr(file_field, "seek"):
            file_field.seek(pos)


class SiteSettings(models.Model):
    site_name = models.CharField(
        "Site name", max_length=120, default="ژورنال توسعه وب"
    )
    brand_tag = models.CharField(
        "Brand tag", max_length=80, default="نسخه مهندسی و سئو"
    )
    site_title = models.CharField(
        "Home SEO title",
        max_length=180,
        default="ژورنال توسعه وب و سئو | مقالات طراحی، کدنویسی و جنگو",
    )
    site_description = models.TextField(
        "Home meta description",
        default=(
            "ژورنال تخصصی توسعه وب با تمرکز بر سئو فنی، HTML معنایی، "
            "طراحی واکنش‌گرا در موبایل و دسکتاپ و بهینه‌سازی سرعت وبلاگ."
        ),
    )
    about_text = models.TextField(
        "Sidebar about text",
        default=(
            "اینجا بدون شلوغی و تبلیغات، تجربه‌های عملی در طراحی رابط کاربری "
            "استاندارد، سئو فنی و توسعه وب با جنگو منتشر می‌شود."
        ),
    )
    footer_description = models.TextField(
        "Footer description",
        default=(
            "معماری سبک، تم تاریک چشم‌نواز، سازگار با موبایل و دسکتاپ و "
            "قدرت‌گرفته از بک‌اند جنگو و SQLite."
        ),
    )
    footer_copyright = models.CharField(
        "Footer copyright",
        max_length=200,
        default="© ۱۴۰۵ ژورنال توسعه وب — طراحی شده با HTML5، CSS3 و جنگو",
    )
    posts_per_page = models.PositiveSmallIntegerField(
        "Posts per page", default=5
    )

    class Meta:
        verbose_name = "Site setting"
        verbose_name_plural = "Site settings"

    def __str__(self) -> str:
        return self.site_name

    @classmethod
    def get_solo(cls) -> "SiteSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class AuthorProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="author_profile",
    )
    display_name = models.CharField("Display name", max_length=100)
    bio = models.TextField(
        "Bio",
        default=(
            "توسعه‌دهنده وب و علاقه‌مند به معماری تمیز، جنگو و سئو فنی. "
            "در این ژورنال تجربه‌های عملی طراحی رابط کاربری سریع و استاندارد را می‌نویسم."
        ),
    )
    avatar = models.FileField(
        "Avatar",
        upload_to="avatars/",
        blank=True,
        validators=[validate_image_or_svg],
    )

    class Meta:
        verbose_name = "Author profile"
        verbose_name_plural = "Author profiles"

    def __str__(self) -> str:
        return self.display_name

    @property
    def avatar_url(self) -> str:
        if self.avatar:
            return self.avatar.url
        return static("images/author-avatar.svg")


class Category(models.Model):
    name = models.CharField("Name", max_length=80, unique=True)
    slug = models.SlugField(
        "Slug", max_length=100, unique=True, allow_unicode=True
    )
    description = models.TextField("Description", blank=True)
    order = models.PositiveIntegerField("Order", default=0)

    class Meta:
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        ordering = ["order", "name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("blog:category_posts", kwargs={"category_slug": self.slug})


class Tag(models.Model):
    name = models.CharField("Name", max_length=60, unique=True)
    slug = models.SlugField(
        "Slug", max_length=80, unique=True, allow_unicode=True
    )

    class Meta:
        verbose_name = "Tag"
        verbose_name_plural = "Tags"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("blog:tag_posts", kwargs={"tag_slug": self.slug})


class MediaAsset(models.Model):
    ASSET_IMAGE = "image"
    ASSET_VIDEO = "video"
    ASSET_CHOICES = [
        (ASSET_IMAGE, "Image"),
        (ASSET_VIDEO, "Video"),
    ]

    title = models.CharField("Title", max_length=160, blank=True)
    asset_type = models.CharField(
        "Asset type", max_length=12, choices=ASSET_CHOICES, default=ASSET_IMAGE
    )
    file = models.FileField("File", upload_to="uploads/%Y/%m/")
    alt_text = models.CharField("Alt text", max_length=255, blank=True)
    width = models.PositiveIntegerField("Width", default=1200)
    height = models.PositiveIntegerField("Height", default=750)
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField("Created at", auto_now_add=True)

    class Meta:
        verbose_name = "Media asset"
        verbose_name_plural = "Media assets"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title or Path(self.file.name).name


class Post(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_PUBLISHED = "published"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_PUBLISHED, "Published"),
    ]

    title = models.CharField("Title", max_length=220)
    slug = models.SlugField(
        "Slug", max_length=220, unique=True, allow_unicode=True, blank=True
    )
    subtitle = models.TextField("Subtitle / Summary")

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="posts",
    )
    tags = models.ManyToManyField(
        Tag, blank=True, related_name="posts"
    )
    author = models.ForeignKey(
        AuthorProfile,
        on_delete=models.PROTECT,
        related_name="posts",
    )

    cover_image = models.FileField(
        "Cover image",
        upload_to="covers/%Y/%m/",
        blank=True,
        validators=[validate_image_or_svg],
    )
    cover_static_fallback = models.CharField(
        "Static cover fallback",
        max_length=200,
        blank=True,
        help_text="Example: images/post-seo-guide.svg (used when no uploaded cover is set)",
    )
    cover_alt = models.CharField("Cover alt text", max_length=255, blank=True)
    cover_caption = models.CharField("Cover caption", max_length=300, blank=True)
    cover_width = models.PositiveIntegerField("Cover width", default=1200)
    cover_height = models.PositiveIntegerField("Cover height", default=750)

    content = models.TextField("Content (Markdown + Rich Blocks)")
    content_html = models.TextField("Rendered HTML", blank=True, editable=False)
    toc_json = models.JSONField("Table of contents", default=list, blank=True, editable=False)

    reading_time_minutes = models.PositiveIntegerField(
        "Reading time (minutes)",
        default=0,
        help_text="Leave 0 to auto-calculate from article word count.",
    )

    # SEO Fields
    meta_title = models.CharField("Meta title", max_length=220, blank=True)
    meta_description = models.CharField(
        "Meta description", max_length=320, blank=True
    )
    canonical_url = models.URLField("Custom canonical URL", blank=True)

    # Editorial State
    status = models.CharField(
        "Status", max_length=16, choices=STATUS_CHOICES, default=STATUS_DRAFT
    )
    is_featured = models.BooleanField("Featured spotlight", default=False)
    is_editor_pick = models.BooleanField("Editor pick", default=False)
    published_at = models.DateTimeField("Published at", null=True, blank=True)
    created_at = models.DateTimeField("Created at", auto_now_add=True)
    updated_at = models.DateTimeField("Updated at", auto_now=True)

    # Analytics Counters
    view_count = models.PositiveIntegerField("Total views", default=0)
    unique_view_count = models.PositiveIntegerField("Unique viewers", default=0)
    read_count = models.PositiveIntegerField("Full reads", default=0)

    class Meta:
        verbose_name = "Post"
        verbose_name_plural = "Posts"
        ordering = ["-published_at", "-created_at"]
        indexes = [
            models.Index(fields=["status", "-published_at"]),
            models.Index(fields=["slug"]),
        ]

    def __str__(self) -> str:
        return self.title

    def _generate_unique_slug(self) -> str:
        base = slugify(self.title, allow_unicode=True) or "post"
        candidate = base
        counter = 2
        qs = Post.objects.exclude(pk=self.pk)
        while qs.filter(slug=candidate).exists():
            candidate = f"{base}-{counter}"
            counter += 1
        return candidate

    def save(self, *args, **kwargs) -> None:
        update_fields = kwargs.get("update_fields")
        analytics_only = update_fields and set(update_fields).issubset(
            {"view_count", "unique_view_count", "read_count"}
        )
        if not analytics_only:
            if not self.slug:
                self.slug = self._generate_unique_slug()
            if self.status == self.STATUS_PUBLISHED and self.published_at is None:
                self.published_at = timezone.now()
            rendered_html, toc = render_article_content(self.content)
            self.content_html = rendered_html
            self.toc_json = toc
            if not self.reading_time_minutes:
                self.reading_time_minutes = estimate_reading_time(self.content)
            if not self.cover_alt:
                self.cover_alt = self.title
            if self.cover_image:
                w, h = _extract_image_dimensions(self.cover_image)
                self.cover_width = w
                self.cover_height = h
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("blog:post_detail", kwargs={"slug": self.slug})

    def get_cover_url(self) -> str:
        if self.cover_image:
            return self.cover_image.url
        if self.cover_static_fallback:
            return static(self.cover_static_fallback)
        return static("images/post-seo-guide.svg")

    @property
    def effective_meta_title(self) -> str:
        return self.meta_title or self.title

    @property
    def effective_meta_description(self) -> str:
        return (self.meta_description or self.subtitle)[:300]

    @property
    def read_rate_percent(self) -> int:
        if self.unique_view_count <= 0:
            return 0
        return min(100, round((self.read_count / self.unique_view_count) * 100))


class PostView(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="views",
    )
    visitor_key = models.CharField("Visitor key", max_length=64, db_index=True)
    ip_address = models.GenericIPAddressField("IP address", null=True, blank=True)
    user_agent = models.CharField("User agent", max_length=300, blank=True)
    hit_count = models.PositiveIntegerField("Hit count", default=1)
    has_read = models.BooleanField("Has read", default=False)
    max_scroll_percent = models.PositiveSmallIntegerField("Max scroll (%)", default=0)
    first_viewed_at = models.DateTimeField("First viewed at", auto_now_add=True)
    last_viewed_at = models.DateTimeField("Last viewed at", auto_now=True)
    read_at = models.DateTimeField("Read completed at", null=True, blank=True)

    class Meta:
        verbose_name = "Post view"
        verbose_name_plural = "Post views"
        unique_together = [("post", "visitor_key")]
        ordering = ["-last_viewed_at"]

    def __str__(self) -> str:
        state = "Read" if self.has_read else "Viewed"
        return f"{self.post.title} — {state}"
