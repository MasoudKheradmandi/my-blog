from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import authenticate, login, logout
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, F, Max, Q, Sum
from django.http import HttpRequest, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template import loader
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .forms import CategoryForm, PostEditorForm
from .models import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
    AuthorProfile,
    Category,
    MediaAsset,
    Post,
    PostView,
    SiteSettings,
    Tag,
    _extract_image_dimensions,
    validate_image_or_svg,
)
from .rendering import (
    count_html_words,
    estimate_reading_time,
    extract_faq_items,
    render_article_content,
)


def _get_client_ip(request: HttpRequest) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _get_visitor_key(request: HttpRequest) -> str:
    if not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key or ""
    if session_key:
        raw = f"sess:{session_key}"
    else:
        ip = _get_client_ip(request) or "0.0.0.0"
        ua = request.META.get("HTTP_USER_AGENT", "")
        raw = f"anon:{ip}:{ua}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _sidebar_data():
    categories = Category.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=Post.STATUS_PUBLISHED))
    ).order_by("order", "name")
    editor_picks = (
        Post.objects.filter(status=Post.STATUS_PUBLISHED, is_editor_pick=True)
        .select_related("category", "author")
        .order_by("-published_at")[:4]
    )
    return categories, editor_picks


@require_GET
def post_list(
    request: HttpRequest,
    category_slug: str | None = None,
    tag_slug: str | None = None,
) -> HttpResponse:
    site_settings = SiteSettings.get_solo()
    published_qs = (
        Post.objects.filter(status=Post.STATUS_PUBLISHED)
        .select_related("category", "author")
        .prefetch_related("tags")
        .order_by("-published_at", "-created_at")
    )

    active_category = None
    active_tag = None
    search_query = (request.GET.get("q") or "").strip()

    if category_slug:
        active_category = get_object_or_404(Category, slug=category_slug)
        published_qs = published_qs.filter(category=active_category)
    elif request.GET.get("category"):
        active_category = get_object_or_404(Category, slug=request.GET["category"])
        published_qs = published_qs.filter(category=active_category)

    if tag_slug:
        active_tag = get_object_or_404(Tag, slug=tag_slug)
        published_qs = published_qs.filter(tags=active_tag)

    if search_query:
        published_qs = published_qs.filter(
            Q(title__icontains=search_query)
            | Q(subtitle__icontains=search_query)
            | Q(content__icontains=search_query)
        )

    is_filtered = bool(active_category or active_tag or search_query)
    spotlight_post = None
    feed_qs = published_qs

    if not is_filtered:
        spotlight_post = (
            published_qs.filter(is_featured=True).first() or published_qs.first()
        )
        if spotlight_post and published_qs.count() > 1:
            feed_qs = published_qs.exclude(pk=spotlight_post.pk)

    paginator = Paginator(feed_qs, max(1, site_settings.posts_per_page))
    page_obj = paginator.get_page(request.GET.get("page"))

    categories, editor_picks = _sidebar_data()
    total_published_count = Post.objects.filter(status=Post.STATUS_PUBLISHED).count()
    filtered_count = published_qs.count()

    # Clean SEO canonical, pagination rel links, meta tags, and robots directive
    home_abs_url = request.build_absolute_uri(reverse("blog:home"))
    if active_category:
        base_path = active_category.get_absolute_url()
    elif active_tag:
        base_path = active_tag.get_absolute_url()
    else:
        base_path = reverse("blog:home")
    base_abs_url = request.build_absolute_uri(base_path)

    if search_query:
        canonical_url = home_abs_url
        robots_directive = "noindex, follow"
    else:
        canonical_url = (
            f"{base_abs_url}?page={page_obj.number}" if page_obj.number > 1 else base_abs_url
        )
        if (active_category or active_tag) and filtered_count == 0:
            robots_directive = "noindex, follow"
        else:
            robots_directive = (
                "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
            )

    prev_url = None
    next_url = None
    if not search_query:
        if page_obj.has_previous():
            prev_num = page_obj.previous_page_number()
            prev_url = f"{base_abs_url}?page={prev_num}" if prev_num > 1 else base_abs_url
        if page_obj.has_next():
            next_url = f"{base_abs_url}?page={page_obj.next_page_number()}"

    if active_category:
        seo_title = f"{active_category.name} | {site_settings.site_name}"
        seo_description = (
            active_category.description.strip()
            or f"مقالات و آموزش‌های تخصصی درباره {active_category.name} در {site_settings.site_name}."
        )
    elif active_tag:
        seo_title = f"برچسب #{active_tag.name} | {site_settings.site_name}"
        seo_description = (
            f"فهرست کامل مقالات مرتبط با #{active_tag.name} در {site_settings.site_name}."
        )
    elif search_query:
        seo_title = f"جستجو: {search_query} | {site_settings.site_name}"
        seo_description = site_settings.site_description
    else:
        seo_title = site_settings.site_title
        seo_description = site_settings.site_description

    lead_post = spotlight_post or (page_obj.object_list[0] if page_obj.object_list else None)
    if lead_post:
        og_image_url = request.build_absolute_uri(lead_post.get_cover_url())
        og_image_alt = lead_post.cover_alt
        og_image_width = lead_post.cover_width
        og_image_height = lead_post.cover_height
    else:
        og_image_url = request.build_absolute_uri("/static/images/post-seo-guide.svg")
        og_image_alt = site_settings.site_name
        og_image_width = 1200
        og_image_height = 750

    if active_category or active_tag:
        archive_label = active_category.name if active_category else f"#{active_tag.name}"
        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "CollectionPage",
                    "name": seo_title,
                    "description": seo_description,
                    "url": canonical_url,
                    "inLanguage": "fa-IR",
                    "isPartOf": {"@type": "WebSite", "url": home_abs_url, "name": site_settings.site_name},
                },
                {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1, "name": "خانه", "item": home_abs_url},
                        {"@type": "ListItem", "position": 2, "name": archive_label, "item": base_abs_url},
                    ],
                },
            ],
        }
    else:
        json_ld = {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "WebSite",
                    "name": site_settings.site_name,
                    "url": home_abs_url,
                    "inLanguage": "fa-IR",
                    "potentialAction": {
                        "@type": "SearchAction",
                        "target": f"{home_abs_url}?q={{search_term_string}}",
                        "query-input": "required name=search_term_string",
                    },
                },
                {
                    "@type": "Blog",
                    "name": site_settings.site_name,
                    "description": site_settings.site_description,
                    "url": home_abs_url,
                    "inLanguage": "fa-IR",
                    "publisher": {
                        "@type": "Organization",
                        "name": site_settings.site_name,
                        "logo": {
                            "@type": "ImageObject",
                            "url": request.build_absolute_uri(static("images/myimage.jpg")),
                        },
                    },
                    "blogPost": [
                        {
                            "@type": "BlogPosting",
                            "headline": p.title,
                            "url": request.build_absolute_uri(p.get_absolute_url()),
                            "image": request.build_absolute_uri(p.get_cover_url()),
                            "datePublished": (p.published_at or p.created_at).isoformat(),
                            "author": {"@type": "Person", "name": p.author.display_name},
                        }
                        for p in list(published_qs[:5])
                    ],
                },
            ],
        }

    context = {
        "spotlight_post": spotlight_post,
        "page_obj": page_obj,
        "posts": page_obj.object_list,
        "categories": categories,
        "editor_picks": editor_picks,
        "active_category": active_category,
        "active_tag": active_tag,
        "search_query": search_query,
        "is_filtered": is_filtered,
        "total_published_count": total_published_count,
        "filtered_count": filtered_count,
        "canonical_url": canonical_url,
        "prev_url": prev_url,
        "next_url": next_url,
        "robots_directive": robots_directive,
        "seo_title": seo_title,
        "seo_description": seo_description,
        "og_image_url": og_image_url,
        "og_image_alt": og_image_alt,
        "og_image_width": og_image_width,
        "og_image_height": og_image_height,
        "json_ld_str": json.dumps(json_ld, ensure_ascii=False),
    }
    return render(request, "blog/index.html", context)


@require_GET
def post_detail(request: HttpRequest, slug: str) -> HttpResponse:
    site_settings = SiteSettings.get_solo()
    post = get_object_or_404(
        Post.objects.select_related("category", "author").prefetch_related("tags"),
        slug=slug,
    )

    if post.status != Post.STATUS_PUBLISHED and not request.user.is_staff:
        return HttpResponseForbidden("این مقاله هنوز منتشر نشده است.")

    if post.status == Post.STATUS_PUBLISHED and request.GET.get("preview") != "1":
        visitor_key = _get_visitor_key(request)
        ip_addr = _get_client_ip(request)
        ua = (request.META.get("HTTP_USER_AGENT") or "")[:300]
        with transaction.atomic():
            pv, created = PostView.objects.get_or_create(
                post=post,
                visitor_key=visitor_key,
                defaults={
                    "ip_address": ip_addr,
                    "user_agent": ua,
                    "hit_count": 1,
                },
            )
            if created:
                Post.objects.filter(pk=post.pk).update(
                    view_count=F("view_count") + 1,
                    unique_view_count=F("unique_view_count") + 1,
                )
            else:
                PostView.objects.filter(pk=pv.pk).update(
                    hit_count=F("hit_count") + 1,
                    last_viewed_at=timezone.now(),
                )
                Post.objects.filter(pk=post.pk).update(view_count=F("view_count") + 1)
        post.refresh_from_db(fields=["view_count", "unique_view_count", "read_count"])

    same_cat = list(
        Post.objects.filter(status=Post.STATUS_PUBLISHED, category=post.category)
        .exclude(pk=post.pk)
        .select_related("category", "author")
        .order_by("-published_at")[:3]
    )
    related_posts = list(same_cat)
    if len(related_posts) < 3:
        exclude_ids = [post.pk] + [p.pk for p in related_posts]
        more = list(
            Post.objects.filter(status=Post.STATUS_PUBLISHED)
            .exclude(pk__in=exclude_ids)
            .select_related("category", "author")
            .order_by("-published_at")[: 3 - len(related_posts)]
        )
        related_posts.extend(more)

    absolute_url = post.canonical_url or request.build_absolute_uri(post.get_absolute_url())
    cover_abs_url = request.build_absolute_uri(post.get_cover_url())
    home_abs_url = request.build_absolute_uri(reverse("blog:home"))
    cat_abs_url = request.build_absolute_uri(post.category.get_absolute_url())
    published_iso = (post.published_at or post.created_at).isoformat()
    modified_iso = post.updated_at.isoformat()

    word_count = count_html_words(post.content_html)
    faq_items = extract_faq_items(post.content_html)

    graph: list[dict] = [
        {
            "@type": "BlogPosting",
            "mainEntityOfPage": {"@type": "WebPage", "@id": absolute_url},
            "url": absolute_url,
            "headline": post.title,
            "description": post.effective_meta_description,
            "image": [
                {
                    "@type": "ImageObject",
                    "url": cover_abs_url,
                    "width": post.cover_width,
                    "height": post.cover_height,
                }
            ],
            "datePublished": published_iso,
            "dateModified": modified_iso,
            "inLanguage": "fa-IR",
            "isAccessibleForFree": True,
            "wordCount": word_count,
            "timeRequired": f"PT{max(1, post.reading_time_minutes)}M",
            "author": {"@type": "Person", "name": post.author.display_name},
            "publisher": {
                "@type": "Organization",
                "name": site_settings.site_name,
                "logo": {
                    "@type": "ImageObject",
                    "url": request.build_absolute_uri(static("images/myimage.jpg")),
                },
            },
            "articleSection": post.category.name,
            "keywords": ", ".join(post.tags.values_list("name", flat=True)),
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "خانه", "item": home_abs_url},
                {
                    "@type": "ListItem",
                    "position": 2,
                    "name": post.category.name,
                    "item": cat_abs_url,
                },
                {
                    "@type": "ListItem",
                    "position": 3,
                    "name": post.title,
                    "item": absolute_url,
                },
            ],
        },
    ]

    if faq_items:
        graph.append(
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": item["question"],
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": item["answer"],
                        },
                    }
                    for item in faq_items
                ],
            }
        )

    json_ld = {"@context": "https://schema.org", "@graph": graph}

    context = {
        "post": post,
        "related_posts": related_posts,
        "absolute_url": absolute_url,
        "cover_abs_url": cover_abs_url,
        "track_read_url": reverse("blog:track_post_read", kwargs={"slug": post.slug}),
        "json_ld_str": json.dumps(json_ld, ensure_ascii=False),
    }
    return render(request, "blog/post_detail.html", context)


@require_POST
def track_post_read(request: HttpRequest, slug: str) -> JsonResponse:
    """Record read completion once per visitor when they scroll through the article."""
    post = get_object_or_404(Post, slug=slug, status=Post.STATUS_PUBLISHED)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        payload = {}

    try:
        progress = int(payload.get("progress", 0))
    except (TypeError, ValueError):
        progress = 0
    progress = max(0, min(100, progress))

    visitor_key = _get_visitor_key(request)
    ip_addr = _get_client_ip(request)
    ua = (request.META.get("HTTP_USER_AGENT") or "")[:300]

    with transaction.atomic():
        pv, created = PostView.objects.get_or_create(
            post=post,
            visitor_key=visitor_key,
            defaults={
                "ip_address": ip_addr,
                "user_agent": ua,
                "hit_count": 1,
                "max_scroll_percent": progress,
            },
        )
        if created:
            Post.objects.filter(pk=post.pk).update(
                view_count=F("view_count") + 1,
                unique_view_count=F("unique_view_count") + 1,
            )

        if progress > pv.max_scroll_percent:
            PostView.objects.filter(pk=pv.pk).update(max_scroll_percent=progress)

        marked_read = False
        if progress >= 65:
            updated = PostView.objects.filter(pk=pv.pk, has_read=False).update(
                has_read=True,
                read_at=timezone.now(),
                max_scroll_percent=max(pv.max_scroll_percent, progress),
            )
            if updated == 1:
                Post.objects.filter(pk=post.pk).update(read_count=F("read_count") + 1)
                marked_read = True

    post.refresh_from_db(fields=["unique_view_count", "read_count"])
    return JsonResponse(
        {
            "ok": True,
            "marked_read": marked_read,
            "unique_view_count": post.unique_view_count,
            "read_count": post.read_count,
        }
    )


def dashboard_login(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("blog:dashboard_home")

    error = ""
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        user = authenticate(request, username=username, password=password)
        if user is not None and user.is_staff:
            login(request, user)
            next_url = request.POST.get("next") or request.GET.get("next") or ""
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("blog:dashboard_home")
        error = "نام کاربری یا رمز عبور نادرست است یا دسترسی نویسنده ندارید."

    return render(request, "blog/dashboard/login.html", {"error": error})


@require_POST
def dashboard_logout(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("blog:home")


@staff_member_required(login_url="blog:dashboard_login")
@require_GET
def dashboard_home(request: HttpRequest) -> HttpResponse:
    posts_qs = (
        Post.objects.select_related("category", "author")
        .prefetch_related("tags")
        .order_by("-published_at", "-created_at")
    )

    status_filter = request.GET.get("status", "")
    cat_filter = request.GET.get("category", "")
    q = (request.GET.get("q") or "").strip()

    if status_filter in {Post.STATUS_PUBLISHED, Post.STATUS_DRAFT}:
        posts_qs = posts_qs.filter(status=status_filter)
    if cat_filter:
        posts_qs = posts_qs.filter(category__slug=cat_filter)
    if q:
        posts_qs = posts_qs.filter(Q(title__icontains=q) | Q(subtitle__icontains=q))

    aggregates = Post.objects.aggregate(
        total_posts=Count("id"),
        published_posts=Count("id", filter=Q(status=Post.STATUS_PUBLISHED)),
        draft_posts=Count("id", filter=Q(status=Post.STATUS_DRAFT)),
        total_views=Sum("view_count"),
        total_unique_views=Sum("unique_view_count"),
        total_reads=Sum("read_count"),
    )
    total_unique = aggregates["total_unique_views"] or 0
    total_reads = aggregates["total_reads"] or 0
    avg_read_rate = min(100, round((total_reads / total_unique) * 100)) if total_unique > 0 else 0

    context = {
        "posts": posts_qs,
        "categories": Category.objects.all(),
        "status_filter": status_filter,
        "cat_filter": cat_filter,
        "search_query": q,
        "stats": {
            "total_posts": aggregates["total_posts"] or 0,
            "published_posts": aggregates["published_posts"] or 0,
            "draft_posts": aggregates["draft_posts"] or 0,
            "total_views": aggregates["total_views"] or 0,
            "total_unique_views": total_unique,
            "total_reads": total_reads,
            "avg_read_rate": avg_read_rate,
        },
    }
    return render(request, "blog/dashboard/index.html", context)


@staff_member_required(login_url="blog:dashboard_login")
def dashboard_post_create(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = PostEditorForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save()
            messages.success(request, f"مقاله «{post.title}» با موفقیت ذخیره شد.")
            return redirect("blog:dashboard_post_edit", pk=post.pk)
    else:
        default_author = getattr(request.user, "author_profile", None) or AuthorProfile.objects.first()
        form = PostEditorForm(initial={"author": default_author})

    return render(
        request,
        "blog/dashboard/post_form.html",
        {
            "form": form,
            "is_create": True,
            "recent_assets": MediaAsset.objects.all()[:12],
        },
    )


@staff_member_required(login_url="blog:dashboard_login")
def dashboard_post_edit(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk)
    if request.method == "POST":
        form = PostEditorForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            post = form.save()
            messages.success(request, f"تغییرات مقاله «{post.title}» ذخیره شد.")
            return redirect("blog:dashboard_post_edit", pk=post.pk)
    else:
        form = PostEditorForm(instance=post)

    return render(
        request,
        "blog/dashboard/post_form.html",
        {
            "form": form,
            "post": post,
            "is_create": False,
            "recent_assets": MediaAsset.objects.all()[:12],
        },
    )


@staff_member_required(login_url="blog:dashboard_login")
@require_POST
def dashboard_post_toggle_status(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk)
    if post.status == Post.STATUS_PUBLISHED:
        post.status = Post.STATUS_DRAFT
        messages.info(request, f"مقاله «{post.title}» به حالت پیش‌نویس منتقل شد.")
    else:
        post.status = Post.STATUS_PUBLISHED
        messages.success(request, f"مقاله «{post.title}» منتشر شد.")
    post.save()
    return redirect("blog:dashboard_home")


@staff_member_required(login_url="blog:dashboard_login")
@require_POST
def dashboard_post_delete(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk)
    title = post.title
    post.delete()
    messages.warning(request, f"مقاله «{title}» حذف شد.")
    return redirect("blog:dashboard_home")


@staff_member_required(login_url="blog:dashboard_login")
def dashboard_categories(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save()
            messages.success(request, f"موضوع «{cat.name}» ایجاد شد.")
            return redirect("blog:dashboard_categories")
    else:
        form = CategoryForm()

    categories = Category.objects.annotate(post_count=Count("posts")).order_by("order", "name")
    return render(
        request,
        "blog/dashboard/categories.html",
        {"form": form, "categories": categories},
    )


@staff_member_required(login_url="blog:dashboard_login")
@require_POST
def api_preview(request: HttpRequest) -> JsonResponse:
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        payload = {}
    source = payload.get("content") or ""
    rendered_html, toc = render_article_content(source)
    reading_time = estimate_reading_time(source)
    return JsonResponse(
        {
            "ok": True,
            "html": rendered_html,
            "toc": toc,
            "reading_time": reading_time,
        }
    )


@staff_member_required(login_url="blog:dashboard_login")
@require_POST
def api_upload_media(request: HttpRequest) -> JsonResponse:
    uploaded = request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"ok": False, "error": "هیچ فایلی انتخاب نشده است."}, status=400)

    ext = os.path.splitext(uploaded.name)[1].lower()
    if ext in ALLOWED_IMAGE_EXTENSIONS:
        try:
            validate_image_or_svg(uploaded)
        except Exception as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)
        asset_type = MediaAsset.ASSET_IMAGE
    elif ext in ALLOWED_VIDEO_EXTENSIONS:
        asset_type = MediaAsset.ASSET_VIDEO
    else:
        return JsonResponse(
            {
                "ok": False,
                "error": "فرمت فایل پشتیبانی نمی‌شود. تصویر (PNG/JPG/WebP/SVG) یا ویدیو (MP4/WebM) آپلود کنید.",
            },
            status=400,
        )

    title = (request.POST.get("title") or Path(uploaded.name).stem)[:160]
    alt_text = (request.POST.get("alt_text") or title)[:255]

    asset = MediaAsset.objects.create(
        title=title,
        asset_type=asset_type,
        file=uploaded,
        alt_text=alt_text,
        uploaded_by=request.user,
    )
    if asset_type == MediaAsset.ASSET_IMAGE:
        w, h = _extract_image_dimensions(asset.file)
        asset.width = w
        asset.height = h
        asset.save(update_fields=["width", "height"])

    return JsonResponse(
        {
            "ok": True,
            "id": asset.pk,
            "url": asset.file.url,
            "title": asset.title,
            "alt": asset.alt_text,
            "asset_type": asset.asset_type,
            "width": asset.width,
            "height": asset.height,
        }
    )


@require_GET
def sitemap_xml(request: HttpRequest) -> HttpResponse:
    posts = (
        Post.objects.filter(status=Post.STATUS_PUBLISHED)
        .select_related("category")
        .order_by("-published_at")
    )
    categories = Category.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=Post.STATUS_PUBLISHED)),
        latest_updated=Max("posts__updated_at", filter=Q(posts__status=Post.STATUS_PUBLISHED)),
    ).filter(published_count__gt=0)
    tags = Tag.objects.annotate(
        published_count=Count("posts", filter=Q(posts__status=Post.STATUS_PUBLISHED))
    ).filter(published_count__gt=0)
    latest_post = posts.first()

    return render(
        request,
        "blog/sitemap.xml",
        {
            "posts": posts,
            "categories": categories,
            "tags": tags,
            "home_lastmod": latest_post.updated_at if latest_post else None,
            "home_url": request.build_absolute_uri(reverse("blog:home")),
        },
        content_type="application/xml; charset=utf-8",
    )


@require_GET
def robots_txt(request: HttpRequest) -> HttpResponse:
    sitemap_url = request.build_absolute_uri(reverse("blog:sitemap_xml"))
    content = (
        "User-agent: *\n"
        "Allow: /\n\n"
        "Disallow: /dashboard/\n"
        "Disallow: /admin/\n"
        "Disallow: /*?q=*\n\n"
        f"Sitemap: {sitemap_url}\n"
    )
    return HttpResponse(content, content_type="text/plain; charset=utf-8")


def custom_404(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    suggested_posts = []
    categories = []
    try:
        suggested_posts = list(
            Post.objects.filter(status=Post.STATUS_PUBLISHED)
            .select_related("category")
            .order_by("-is_featured", "-published_at")[:3]
        )
        categories = list(
            Category.objects.annotate(
                published_count=Count("posts", filter=Q(posts__status=Post.STATUS_PUBLISHED))
            )
            .filter(published_count__gt=0)
            .order_by("order", "name")[:6]
        )
    except Exception:
        suggested_posts = []
        categories = []

    return render(
        request,
        "404.html",
        {
            "suggested_posts": suggested_posts,
            "categories": categories,
        },
        status=404,
    )


def custom_500(request: HttpRequest) -> HttpResponse:
    html = loader.get_template("500.html").render({})
    return HttpResponse(html, status=500, content_type="text/html; charset=utf-8")
