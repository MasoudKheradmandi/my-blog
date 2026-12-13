from __future__ import annotations

import json
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from blog.models import AuthorProfile, Category, MediaAsset, Post, PostView, SiteSettings, Tag
from blog.rendering import render_article_content

User = get_user_model()


class RichRenderingTests(TestCase):
    def test_renders_all_editorial_blocks_and_toc(self):
        md = """## بخش اول سئو

متن با <mark>هایلایت</mark> و <kbd>Ctrl</kbd> + <abbr title="HyperText Markup Language">HTML</abbr>.

```python title="blog/models.py"
print("hello")
```

:::note عنوان نکته
متن داخل باکس نکته
:::

:::info عنوان اطلاعیه
متن اطلاعیه
:::

:::warn عنوان هشدار
متن هشدار
:::

:::faq[open] سوال متداول اول
پاسخ کامل سوال اول
:::

:::dl
HTML :: زبان نشانه‌گذاری وب
:::

:::figure /static/images/post-seo-guide.svg | متن جایگزین | زیرنویس تصویر
:::

:::gallery
/static/images/post-web-vitals.svg | تصویر ۱ | کپشن ۱
/static/images/post-semantic-html.svg | تصویر ۲ | کپشن ۲
:::

:::video https://www.aparat.com/v/abc123 | ویدیو آپارات

| ستون ۱ | ستون ۲ |
| --- | --- |
| الف | ب |

> نقل قول آزمایشی
>
> — منبع معتبر
"""
        html_out, toc = render_article_content(md)
        self.assertEqual(len(toc), 1)
        self.assertEqual(toc[0]["text"], "بخش اول سئو")
        self.assertIn('class="code-block"', html_out)
        self.assertIn("blog/models.py", html_out)
        self.assertIn('class="note-callout"', html_out)
        self.assertIn("note-callout--info", html_out)
        self.assertIn("note-callout--warn", html_out)
        self.assertIn("<details open", html_out)
        self.assertIn('class="details-body"', html_out)
        self.assertIn("<dl>", html_out)
        self.assertIn('class="prose-figure"', html_out)
        self.assertIn('class="media-gallery"', html_out)
        self.assertIn('class="video-embed"', html_out)
        self.assertIn("aparat.com/video/video/embed/videohash/abc123", html_out)
        self.assertIn('class="table-wrap"', html_out)
        self.assertIn("<footer>— منبع معتبر</footer>", html_out)


class BlogFrontendAndAnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        SiteSettings.get_solo()
        cls.staff_user = User.objects.create_user(
            username="editor", password="password123", is_staff=True, is_superuser=True
        )
        cls.author = AuthorProfile.objects.create(
            user=cls.staff_user, display_name="مسعود رضایی"
        )
        cls.cat_seo = Category.objects.create(name="سئو فنی", slug="seo", order=1)
        cls.cat_css = Category.objects.create(name="CSS مدرن", slug="css", order=2)
        cls.tag_html = Tag.objects.create(name="HTML5", slug="html5")

        cls.posts = []
        for idx in range(7):
            p = Post.objects.create(
                title=f"مقاله آزمایشی شماره {idx + 1}",
                subtitle="خلاصه کوتاه برای تست چیدمان و سئو.",
                category=cls.cat_seo if idx % 2 == 0 else cls.cat_css,
                author=cls.author,
                content="## بخش نخست\n\nمحتوای آزمایشی مقاله برای تست رندر و زمان مطالعه.",
                status=Post.STATUS_PUBLISHED,
                is_featured=(idx == 0),
                is_editor_pick=(idx in {0, 1}),
            )
            p.tags.add(cls.tag_html)
            cls.posts.append(p)

        cls.draft_post = Post.objects.create(
            title="پیش‌نویس محرمانه",
            subtitle="این پست نباید در صفحه اصلی دیده شود.",
            category=cls.cat_seo,
            author=cls.author,
            content="## پیش‌نویس\n\nمحتوا",
            status=Post.STATUS_DRAFT,
        )

    def test_home_spotlight_pagination_and_filters(self):
        res = self.client.get(reverse("blog:home"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, self.posts[0].title)
        self.assertNotContains(res, self.draft_post.title)
        self.assertContains(res, "?page=2")

        res_p2 = self.client.get(reverse("blog:home") + "?page=2")
        self.assertEqual(res_p2.status_code, 200)

        res_cat = self.client.get(self.cat_css.get_absolute_url())
        self.assertEqual(res_cat.status_code, 200)
        self.assertContains(res_cat, self.posts[1].title)

        res_tag = self.client.get(self.tag_html.get_absolute_url())
        self.assertEqual(res_tag.status_code, 200)

        res_search = self.client.get(reverse("blog:home") + "?q=شماره 2")
        self.assertEqual(res_search.status_code, 200)
        self.assertContains(res_search, self.posts[1].title)

    def test_post_detail_seo_and_unique_view_and_read_tracking(self):
        post = self.posts[0]
        url = post.get_absolute_url()

        # Visitor 1 visits twice -> unique_view_count=1, view_count=2
        c1 = Client()
        r1 = c1.get(url)
        self.assertEqual(r1.status_code, 200)
        self.assertContains(r1, 'application/ld+json')
        self.assertContains(r1, 'property="og:title"')
        self.assertContains(r1, 'class="post-hero-img"')
        self.assertContains(r1, 'loading="lazy"')
        self.assertNotContains(r1, 'loading="eager"')

        r1_again = c1.get(url)
        self.assertEqual(r1_again.status_code, 200)

        post.refresh_from_db()
        self.assertEqual(post.unique_view_count, 1)
        self.assertEqual(post.view_count, 2)
        self.assertEqual(post.read_count, 0)

        # Visitor 2 visits -> unique_view_count=2, view_count=3
        c2 = Client()
        c2.get(url)
        post.refresh_from_db()
        self.assertEqual(post.unique_view_count, 2)
        self.assertEqual(post.view_count, 3)

        # Visitor 1 finishes reading (>= 65%) twice -> read_count=1 (no double count)
        track_url = reverse("blog:track_post_read", kwargs={"slug": post.slug})
        t1 = c1.post(
            track_url,
            data=json.dumps({"progress": 85}),
            content_type="application/json",
        )
        self.assertEqual(t1.status_code, 200)
        self.assertTrue(t1.json()["marked_read"])

        t1_dup = c1.post(
            track_url,
            data=json.dumps({"progress": 98}),
            content_type="application/json",
        )
        self.assertFalse(t1_dup.json()["marked_read"])

        post.refresh_from_db()
        self.assertEqual(post.read_count, 1)
        self.assertEqual(post.read_rate_percent, 50)

    def test_draft_post_access_control(self):
        res_anon = self.client.get(self.draft_post.get_absolute_url())
        self.assertEqual(res_anon.status_code, 403)

        self.client.force_login(self.staff_user)
        res_staff = self.client.get(self.draft_post.get_absolute_url())
        self.assertEqual(res_staff.status_code, 200)

    def test_sitemap_and_robots_and_rss_and_seo_meta(self):
        # Clean canonical strips tracking params & ?page=1
        home_utm = self.client.get(reverse("blog:home") + "?utm_source=telegram&page=1")
        self.assertEqual(home_utm.status_code, 200)
        self.assertContains(home_utm, '<link rel="canonical" href="http://testserver/">')
        self.assertContains(home_utm, '<link rel="next" href="http://testserver/?page=2">')
        self.assertContains(home_utm, '"@type": "SearchAction"')
        self.assertContains(home_utm, 'type="application/rss+xml"')

        # Page 2 has rel="prev"
        p2 = self.client.get(reverse("blog:home") + "?page=2")
        self.assertContains(p2, '<link rel="prev" href="http://testserver/">')

        # Search page has noindex, follow and canonical pointing to home
        search_res = self.client.get(reverse("blog:home") + "?q=مقاله")
        self.assertContains(search_res, '<meta name="robots" content="noindex, follow">')
        self.assertContains(search_res, '<link rel="canonical" href="http://testserver/">')

        # Category archive uses CollectionPage JSON-LD
        cat_res = self.client.get(self.cat_seo.get_absolute_url())
        self.assertContains(cat_res, '"@type": "CollectionPage"')
        self.assertContains(cat_res, '"@type": "BreadcrumbList"')

        # Post with prose H1 & FAQ emits single H1, FAQPage JSON-LD, wordCount, timeRequired
        faq_post = Post.objects.create(
            title="مقاله سئو با پرسش و پاسخ",
            subtitle="تست اسکیما",
            category=self.cat_seo,
            author=self.author,
            content="# تیتر داخلی\n\n[لینک خارجی](https://example.org)\n\n:::faq سوال تست\nپاسخ تست\n:::",
            status=Post.STATUS_PUBLISHED,
        )
        detail = self.client.get(faq_post.get_absolute_url())
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, '"@type": "FAQPage"')
        self.assertContains(detail, '"wordCount":')
        self.assertContains(detail, '"timeRequired": "PT1M"')
        self.assertContains(detail, 'rel="noopener noreferrer"')
        self.assertNotIn("<h1>تیتر داخلی</h1>", detail.content.decode("utf-8"))
        self.assertIn("<h2 id=", detail.content.decode("utf-8"))

        # Image sitemap, robots, and RSS feed
        sm = self.client.get(reverse("blog:sitemap_xml"))
        self.assertEqual(sm.status_code, 200)
        self.assertContains(sm, "xmlns:image=")
        self.assertContains(sm, "<image:image>")
        self.assertContains(sm, "<loc>http://testserver/</loc>")
        self.assertContains(sm, self.posts[0].get_absolute_url())
        self.assertNotContains(sm, self.draft_post.get_absolute_url())
        self.assertNotContains(sm, self.cat_seo.get_absolute_url())
        self.assertNotContains(sm, self.cat_css.get_absolute_url())
        self.assertNotContains(sm, self.tag_html.get_absolute_url())

        rb = self.client.get(reverse("blog:robots_txt"))
        self.assertEqual(rb.status_code, 200)
        self.assertContains(rb, "Sitemap:")
        self.assertContains(rb, "Disallow: /*?q=*")

        rss = self.client.get(reverse("blog:rss_feed"))
        self.assertEqual(rss.status_code, 200)
        self.assertContains(rss, "<rss")
        self.assertContains(rss, faq_post.title)


class DashboardAndAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        SiteSettings.get_solo()
        cls.staff_user = User.objects.create_user(
            username="admin_tester", password="password123", is_staff=True, is_superuser=True
        )
        cls.author = AuthorProfile.objects.create(
            user=cls.staff_user, display_name="مسعود"
        )
        cls.category = Category.objects.create(name="جنگو", slug="django")

    def test_dashboard_requires_staff_and_shows_counts(self):
        res_anon = self.client.get(reverse("blog:dashboard_home"))
        self.assertEqual(res_anon.status_code, 302)

        post = Post.objects.create(
            title="پست آماردار",
            subtitle="خلاصه",
            category=self.category,
            author=self.author,
            content="## سلام\n\nمتن",
            status=Post.STATUS_PUBLISHED,
            unique_view_count=14,
            view_count=22,
            read_count=9,
        )

        self.client.force_login(self.staff_user)
        res = self.client.get(reverse("blog:dashboard_home"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "پست آماردار")
        self.assertContains(res, "۱۴ نفر")
        self.assertContains(res, "۹ نفر")

        # Django Admin stays English LTR and loads both changelist and post detail without errors
        admin_res = self.client.get("/admin/blog/post/")
        self.assertEqual(admin_res.status_code, 200)
        self.assertContains(admin_res, 'lang="en-us" dir="ltr"')
        self.assertContains(admin_res, "Unique viewers")
        self.assertContains(admin_res, "<strong>14</strong>")

        admin_change = self.client.get(f"/admin/blog/post/{post.pk}/change/")
        self.assertEqual(admin_change.status_code, 200)
        self.assertContains(admin_change, 'lang="en-us" dir="ltr"')
        self.assertContains(admin_change, "rich-studio")

    def test_studio_create_post_preview_and_media_upload(self):
        self.client.force_login(self.staff_user)

        # Preview API
        prev_res = self.client.post(
            reverse("blog:api_preview"),
            data=json.dumps({"content": "## تیتر جدید\n\n:::note نکته\nسلام\n:::"}),
            content_type="application/json",
        )
        self.assertEqual(prev_res.status_code, 200)
        prev_data = prev_res.json()
        self.assertTrue(prev_data["ok"])
        self.assertIn("note-callout", prev_data["html"])
        self.assertEqual(len(prev_data["toc"]), 1)

        # Media Upload API (SVG)
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                svg_file = SimpleUploadedFile(
                    "diagram.svg",
                    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500"></svg>',
                    content_type="image/svg+xml",
                )
                up_res = self.client.post(
                    reverse("blog:api_upload_media"),
                    data={"file": svg_file, "alt_text": "نمودار تست"},
                )
                self.assertEqual(up_res.status_code, 200)
                up_json = up_res.json()
                self.assertTrue(up_json["ok"])
                self.assertEqual(up_json["width"], 800)
                self.assertEqual(MediaAsset.objects.count(), 1)

        # Create Post via Studio Form
        create_res = self.client.post(
            reverse("blog:dashboard_post_create"),
            data={
                "title": "مقاله جدید از استودیو",
                "subtitle": "توضیح کوتاه",
                "category": self.category.pk,
                "author": self.author.pk,
                "tags_input": "جنگو، SQLite",
                "content": "## شروع\n\n:::info اطلاع\nتست موفق\n:::",
                "reading_time_minutes": 0,
                "status": Post.STATUS_PUBLISHED,
            },
        )
        self.assertEqual(create_res.status_code, 302)
        created = Post.objects.get(title="مقاله جدید از استودیو")
        self.assertIn("note-callout--info", created.content_html)
        self.assertEqual(created.tags.count(), 2)

    def test_admin_post_cover_image_upload_and_resave(self):
        from PIL import Image

        self.client.force_login(self.staff_user)
        post = Post.objects.create(
            title="پست با تصویر شاخص",
            subtitle="خلاصه تست تصویر",
            category=self.category,
            author=self.author,
            content="## بخش اول\n\nمحتوا",
            status=Post.STATUS_DRAFT,
        )

        buf = BytesIO()
        Image.new("RGB", (960, 540), color="navy").save(buf, format="PNG")
        png_file = SimpleUploadedFile("cover.png", buf.getvalue(), content_type="image/png")

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(MEDIA_ROOT=tmp_media):
                change_url = f"/admin/blog/post/{post.pk}/change/"
                res = self.client.post(
                    change_url,
                    data={
                        "title": post.title,
                        "slug": post.slug,
                        "subtitle": post.subtitle,
                        "category": self.category.pk,
                        "author": self.author.pk,
                        "status": Post.STATUS_DRAFT,
                        "reading_time_minutes": 0,
                        "cover_image": png_file,
                        "content": post.content,
                    },
                )
                self.assertEqual(res.status_code, 302)

                post.refresh_from_db()
                self.assertTrue(bool(post.cover_image))
                self.assertEqual(post.cover_width, 960)
                self.assertEqual(post.cover_height, 540)

                # Re-saving without replacing the cover image should keep dimensions and work cleanly
                res_resave = self.client.post(
                    change_url,
                    data={
                        "title": "پست با تصویر شاخص ویرایش‌شده",
                        "slug": post.slug,
                        "subtitle": post.subtitle,
                        "category": self.category.pk,
                        "author": self.author.pk,
                        "status": Post.STATUS_PUBLISHED,
                        "reading_time_minutes": 0,
                        "content": post.content,
                    },
                )
                self.assertEqual(res_resave.status_code, 302)
                post.refresh_from_db()
                self.assertEqual(post.cover_width, 960)
                self.assertEqual(post.cover_height, 540)

                # Uploading an SVG cover image should also succeed and parse viewBox dimensions
                svg_file = SimpleUploadedFile(
                    "cover.svg",
                    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720"></svg>',
                    content_type="image/svg+xml",
                )
                res_svg = self.client.post(
                    change_url,
                    data={
                        "title": post.title,
                        "slug": post.slug,
                        "subtitle": post.subtitle,
                        "category": self.category.pk,
                        "author": self.author.pk,
                        "status": Post.STATUS_PUBLISHED,
                        "reading_time_minutes": 0,
                        "cover_image": svg_file,
                        "content": post.content,
                    },
                )
                self.assertEqual(res_svg.status_code, 302)
                post.refresh_from_db()
                self.assertEqual(post.cover_width, 1280)
                self.assertEqual(post.cover_height, 720)

    def test_favicon_served_and_linked_in_templates(self):
        from django.conf import settings

        favicon_path = settings.BASE_DIR / "assets" / "images" / "favicon.ico"
        logo_path = settings.BASE_DIR / "assets" / "images" / "myimage.jpg"
        self.assertTrue(favicon_path.is_file())
        self.assertTrue(logo_path.is_file())

        res = self.client.get("/favicon.ico")
        self.assertEqual(res.status_code, 200)
        body = b"".join(res.streaming_content) if res.streaming else res.content
        self.assertEqual(body, favicon_path.read_bytes())

        post = Post.objects.create(
            title="پست تست لوگو",
            subtitle="خلاصه کوتاه",
            category=self.category,
            author=self.author,
            content="## سلام\n\nمتن",
            status=Post.STATUS_PUBLISHED,
        )

        home_res = self.client.get(reverse("blog:home"))
        self.assertContains(home_res, '<link rel="icon" href="/static/images/favicon.ico"')
        self.assertContains(home_res, 'src="/static/images/myimage.jpg"')
        self.assertContains(home_res, '"url": "http://testserver/static/images/myimage.jpg"')
        self.assertNotContains(home_res, "favicon.svg")

        post_res = self.client.get(post.get_absolute_url())
        self.assertContains(post_res, 'src="/static/images/myimage.jpg"')
        self.assertContains(post_res, '"url": "http://testserver/static/images/myimage.jpg"')

        login_res = self.client.get(reverse("blog:dashboard_login"))
        self.assertContains(login_res, '<link rel="icon" href="/static/images/favicon.ico"')
        self.assertContains(login_res, 'src="/static/images/myimage.jpg"')
        self.assertNotContains(login_res, "favicon.svg")

    def test_login_blocks_open_redirect_and_proxy_https_canonical(self):
        res = self.client.post(
            reverse("blog:dashboard_login") + "?next=https://evil.example/phish",
            data={"username": "admin_tester", "password": "password123"},
        )
        self.assertRedirects(res, reverse("blog:dashboard_home"))

        with override_settings(ALLOWED_HOSTS=["masoudkheradmandi.ir", "testserver"]):
            https_res = self.client.get(
                reverse("blog:home"),
                HTTP_HOST="masoudkheradmandi.ir",
                HTTP_X_FORWARDED_PROTO="https",
            )
            self.assertEqual(https_res.status_code, 200)
            self.assertContains(
                https_res, '<link rel="canonical" href="https://masoudkheradmandi.ir/">'
            )


class ErrorPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        SiteSettings.get_solo()
        cls.staff_user = User.objects.create_user(
            username="err_editor", password="password123", is_staff=True
        )
        cls.author = AuthorProfile.objects.create(
            user=cls.staff_user, display_name="مسعود"
        )
        cls.category = Category.objects.create(name="تست خطا", slug="error-test")
        cls.published_post = Post.objects.create(
            title="مقاله پیشنهادی برای صفحه ۴۰۴",
            subtitle="خلاصه مقاله منتشرشده",
            category=cls.category,
            author=cls.author,
            content="## بخش اول\n\nمتن تست",
            status=Post.STATUS_PUBLISHED,
        )
        cls.draft_post = Post.objects.create(
            title="پیش‌نویس مخفی در ۴۰۴",
            subtitle="نباید نمایش داده شود",
            category=cls.category,
            author=cls.author,
            content="متن مخفی",
            status=Post.STATUS_DRAFT,
        )

    def test_custom_404_page_renders_with_suggestions_and_noindex(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"]):
            res = self.client.get("/nonexistent-editorial-route/")
        self.assertEqual(res.status_code, 404)
        self.assertContains(res, '<meta name="robots" content="noindex, nofollow">', status_code=404)
        self.assertContains(res, "خطای ۴۰۴", status_code=404)
        self.assertContains(res, "/nonexistent-editorial-route/", status_code=404)
        self.assertContains(res, self.published_post.title, status_code=404)
        self.assertNotContains(res, self.draft_post.title, status_code=404)

    def test_custom_500_page_is_standalone_and_executes_zero_queries(self):
        from django.test import RequestFactory
        from blog.views import custom_500

        req = RequestFactory().get("/broken-endpoint/")
        with self.assertNumQueries(0):
            res = custom_500(req)

        self.assertEqual(res.status_code, 500)
        body = res.content.decode("utf-8")
        self.assertIn('<meta name="robots" content="noindex, nofollow">', body)
        self.assertIn("خطای ۵۰۰", body)
        self.assertIn('href="/"', body)
        self.assertIn("window.location.reload()", body)
