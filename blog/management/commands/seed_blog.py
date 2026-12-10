from __future__ import annotations

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from blog.models import AuthorProfile, Category, Post, SiteSettings, Tag

User = get_user_model()


SEO_GUIDE_CONTENT = """## ۱. تگ‌های پایه و متاهای ضروری در بخش Head

اولین چیزی که خزنده‌های گوگل بررسی می‌کنند بخش `<head>` صفحه است. داشتن یک `<title>` یکتا (ترجیحاً بین ۴۵ تا ۶۰ کاراکتر) و یک `meta description` دقیق باعث <mark>افزایش نرخ کلیک (<abbr title="Click-Through Rate">CTR</abbr>)</mark> در نتایج جستجو می‌شود.

همچنین تعریف تگ `canonical` از ایجاد محتوای تکراری در آدرس‌های دارای پارامتر جلوگیری می‌کند و می‌توانید با زدن کلیدهای <kbd>Ctrl</kbd> + <kbd>U</kbd> در مرورگر، خروجی سورس صفحه را بررسی کنید. برای آشنایی با [جدول کامل تگ‌ها](#جدول-مقایسه-تگهای-کلیدی-سئو) به بخش چهارم بروید.

```html title="templates/blog/post_detail.html"
<title>{{ post.effective_meta_title }} | ژورنال توسعه وب</title>
<meta name="description" content="{{ post.effective_meta_description }}">
<link rel="canonical" href="{{ absolute_url }}">
<meta name="robots" content="index, follow, max-image-preview:large">
```

## ۲. ساختار سلسله‌مراتبی تیترها، لیست‌ها و نقل‌قول

در هر صفحه وبلاگ باید دقیقاً یک تگ `<h1>` برای عنوان اصلی مقاله وجود داشته باشد. بخش‌های بعدی به ترتیب با `<h2>`، `<h3>` و `<h4>` دسته‌بندی می‌شوند.

### لیست نشانه‌دار و شماره‌دار

- استفاده از `<main>` برای مشخص کردن محتوای اصلی صفحه
- استفاده از `<article>` برای بدنه مستقل هر پست وبلاگ
- استفاده از `<time datetime="...">` برای خوانایی دقیق تاریخ انتشار
- استفاده از `<nav aria-label="...">` برای منو، مسیر راهنما و صفحه‌بندی

#### واژه‌نامه سریع تگ‌های کاربردی (Definition List)

:::dl
<figure> و <figcaption> :: برای نمایش تصاویر، نمودارها یا ویدیوها همراه با زیرنویس توضیحی استاندارد در سئو.
<details> و <summary> :: ایجاد بخش پرسش و پاسخ بازشونده بدون نیاز به حتی یک خط جاوااسکریپت.
:::

> تگ‌های معنایی نه تنها درک ساختار صفحه را برای موتورهای جستجو آسان می‌کنند، بلکه دسترس‌پذیری سایت را برای صفحه‌خوان‌ها نیز به شکل چشمگیری بالا می‌برند.
>
> — راهنمای استانداردهای وب (MDN Web Docs)

---

## ۳. تصاویر و ویدیو در بدنه مقاله

در این قالب می‌توانید هم تصاویر تکی با کپشن، هم گالری دوتایی کنار هم و هم **ویدیوی HTML5** یا **پخش‌کننده امبد (آپارات و یوتیوب)** را با نسبت تصویر ثابت <ins>۱۶:۹</ins> قرار دهید.

:::figure /static/images/post-responsive-css.svg | نمونه نمایش تصویر داخل متن مقاله در موبایل و دسکتاپ | تصویر تکی داخل مقاله با کادر تیره و زیرنویس متمرکز

:::gallery
/static/images/post-web-vitals.svg | نمودار بهبود سرعت Core Web Vitals | تصویر ۱: بهینه‌سازی شاخص LCP
/static/images/post-semantic-html.svg | نمودار ساختار معنایی HTML5 | تصویر ۲: معماری تگ‌های معنایی
:::

<figure class="video-figure">
  <video class="video-player" controls preload="metadata" poster="/static/images/video-poster.svg" width="1200" height="675">
    مرورگر شما از پخش ویدیوی HTML5 پشتیبانی نمی‌کند.
  </video>
  <figcaption>نمونه پخش‌کننده ویدیوی HTML5 با پوستر سفارشی (برای آپارات یا یوتیوب نیز پشتیبانی خودکار فعال است)</figcaption>
</figure>

:::note نکته کلیدی برای سرعت بارگذاری تصاویر:
تصویر شاخص بالای صفحه را با `loading="eager"` و `fetchpriority="high"` لود کنید، اما برای تامنیل‌ها و تصاویر داخل متن از `loading="lazy"` استفاده نمایید.
:::

:::info نکته سئویی برای ویدیو:
حتماً برای تگ `<video>` صفت `poster` و `preload="metadata"` بگذارید تا قبل از کلیک کاربر، حجم صفحه بالا نرود.
:::

:::warn هشدار مهم:
از گذاشتن تصاویر بدون صفت `alt` یا بدون `width` و `height` خودداری کنید تا امتیاز <del>CLS ضعیف</del> به صفر برسد.
:::

## ۴. جدول مقایسه تگ‌های کلیدی سئو

جدول زیر روی موبایل به‌صورت خودکار اسکرول افقی نرم می‌گیرد تا ظاهر صفحه به هم نریزد:

| تگ / متا | محل قرارگیری | کاربرد اصلی در سئو | وضعیت |
| --- | --- | --- | --- |
| `<title>` | بخش Head | نمایش عنوان صفحه در نتایج گوگل | الزامی |
| `canonical` | بخش Head | جلوگیری از ایندکس لینک‌های تکراری | الزامی |
| `og:image` | بخش Head | نمایش تامنیل در تلگرام، واتساپ و لینکدین | بسیار مهم |
| `JSON-LD` | بخش Head | دریافت Rich Snippet مقاله و مسیر صفحه | پیشرفته |

## ۵. پرسش‌های متداول (آکاردئون بدون جاوااسکریپت)

:::faq[open] آیا می‌توانم ویدیوهای آپارات یا یوتیوب را هم در مقاله بگذارم؟
بله؛ کافی است در ویرایشگر روی دکمه **ویدیو** کلیک کنید و لینک آپارات یا یوتیوب را وارد کنید تا به‌صورت خودکار با نسبت ۱۶:۹ در موبایل و دسکتاپ ریسپانسیو شود.
:::

:::faq چطور از گالری تصاویر و باکس‌های نکته در استودیو نویسندگی استفاده کنم؟
در استودیو نویسندگی همین سایت (و پنل ادمین)، نوار ابزار آماده برای افزودن تیترها، بلوک کد با نام فایل، باکس‌های نکته، جدول، تصویر با زیرنویس و گالری دوتایی قرار داده شده و همه‌چیز با پیش‌نمایش زنده کار می‌کند.
:::
"""


class Command(BaseCommand):
    help = "Seed initial categories, tags, author profile, admin user, and rich Persian blog posts."

    def handle(self, *args, **options) -> None:
        SiteSettings.get_solo()

        admin_user, user_created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@example.com",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if user_created:
            admin_user.set_password("admin1234")
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Created default admin user: admin / admin1234"))

        author, _ = AuthorProfile.objects.get_or_create(
            display_name="مسعود رضایی",
            defaults={
                "user": admin_user,
                "bio": (
                    "توسعه‌دهنده وب و علاقه‌مند به معماری تمیز، جنگو و سئو فنی. "
                    "در این ژورنال تجربه‌های عملی طراحی رابط کاربری سریع و استاندارد را می‌نویسم."
                ),
            },
        )
        if not author.user:
            author.user = admin_user
            author.save(update_fields=["user"])

        cat_specs = [
            ("سئو فنی و اسکیما", "technical-seo", 1),
            ("HTML5 و CSS مدرن", "html-css", 2),
            ("بهینه‌سازی سرعت", "web-performance", 3),
            ("بک‌اند و جنگو", "django-backend", 4),
            ("رابط کاربری", "ui-typography", 5),
        ]
        categories: dict[str, Category] = {}
        for name, slug, order in cat_specs:
            cat, _ = Category.objects.get_or_create(
                slug=slug, defaults={"name": name, "order": order}
            )
            categories[slug] = cat

        tag_specs = [
            ("سئو_فنی", "technical-seo"),
            ("HTML5", "html5"),
            ("تم_دارک", "dark-theme"),
            ("اسکیما", "schema"),
            ("CSS_Grid", "css-grid"),
            ("Core_Web_Vitals", "core-web-vitals"),
            ("جنگو", "django"),
        ]
        tags: dict[str, Tag] = {}
        for name, slug in tag_specs:
            tag, _ = Tag.objects.get_or_create(slug=slug, defaults={"name": name})
            tags[slug] = tag

        now = timezone.now()
        posts_data = [
            {
                "slug": "technical-seo-html-guide",
                "title": "راهنمای جامع سئو فنی در HTML: از تگ‌های متا تا داده‌های ساختاریافته",
                "subtitle": (
                    "بررسی دقیق تمام جزئیاتی که قبل از اتصال قالب به جنگو باید در کد HTML رعایت کنید؛ "
                    "از تگ canonical و Open Graph تا JSON-LD و جلوگیری از پرش تصویر."
                ),
                "category": categories["technical-seo"],
                "cover_static_fallback": "images/post-seo-guide.svg",
                "cover_alt": "تصویر شاخص راهنمای جامع سئو فنی و ساختار متا در HTML",
                "cover_caption": "ترکیب HTML معنایی، متا تگ‌های دقیق و تصاویر با ابعاد مشخص، پایه سئوی موفق است.",
                "content": SEO_GUIDE_CONTENT,
                "reading_time_minutes": 7,
                "is_featured": True,
                "is_editor_pick": True,
                "published_at": now - timedelta(hours=2),
                "tags": ["technical-seo", "html5", "dark-theme", "schema"],
            },
            {
                "slug": "responsive-css-grid-flexbox",
                "title": "طراحی واکنش‌گرا برای موبایل و دسکتاپ با CSS Grid و Flexbox",
                "subtitle": (
                    "چگونه یک چیدمان موبایل‌محور بسازیم که بدون وابستگی به فریم‌ورک‌های سنگین، "
                    "روی گوشی و مانیتور عریض بی‌نقص نمایش داده شود."
                ),
                "category": categories["html-css"],
                "cover_static_fallback": "images/post-responsive-css.svg",
                "cover_alt": "طراحی واکنش‌گرا در موبایل و دسکتاپ با CSS Grid",
                "cover_caption": "استفاده ترکیبی از CSS Grid برای چیدمان صفحه و Flexbox برای جزئیات کارت‌ها.",
                "content": """## چیدمان موبایل‌محور بدون فریم‌ورک اضافه

در طراحی وب مدرن، با چند خط CSS استاندارد می‌توانید ساختاری بسازید که روی موبایل تک‌ستونه و خوانا و روی دسکتاپ دست‌کم دوستونه با ستون کناری چسبان باشد.

```css title="assets/css/style.css"
@media (min-width: 64rem) {
  .magazine-layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 21rem;
    gap: 3rem;
  }
}
```

:::note نکته مهم درباره minmax(0, 1fr):
قرار دادن `minmax(0, 1fr)` از سرریز شدن بلوک‌های کد و جداول در ستون اصلی گرید جلوگیری می‌کند.
:::

## استفاده هوشمندانه از clamp برای تایپوگرافی

به جای نوشتن چندین Media Query برای اندازه تیترها، تابع `clamp()` اندازه فونت را بین موبایل و دسکتاپ به نرمی مقیاس‌پذیر می‌کند.
""",
                "reading_time_minutes": 5,
                "is_featured": False,
                "is_editor_pick": False,
                "published_at": now - timedelta(days=2),
                "tags": ["html5", "css-grid", "dark-theme"],
            },
            {
                "slug": "core-web-vitals-blog-speed",
                "title": "بهینه‌سازی Core Web Vitals و امتیاز سرعت در وبلاگ‌های مدرن",
                "subtitle": (
                    "تعیین ابعاد دقیق تامنیل‌ها، بارگذاری تنبل و کاهش منابع مسدودکننده رندر "
                    "برای رسیدن به امتیاز سبز گوگل لایت‌هاوس."
                ),
                "category": categories["web-performance"],
                "cover_static_fallback": "images/post-web-vitals.svg",
                "cover_alt": "بهینه‌سازی سرعت بارگذاری و Core Web Vitals",
                "cover_caption": "سه شاخص کلیدی LCP، INP و CLS در ارزیابی تجربه کاربری گوگل.",
                "content": """## کاهش LCP به زیر یک ثانیه

بزرگ‌ترین عنصر محتوایی صفحه معمولاً تصویر شاخص مقاله است. برای این تصویر باید صفت‌های `loading="eager"` و `fetchpriority="high"` را تنظیم کنید.

| شاخص | هدف استاندارد | راهکار کلیدی |
| --- | --- | --- |
| LCP | زیر ۲.۵ ثانیه | اولویت‌دهی به تصویر شاخص |
| CLS | نزدیک به صفر | تعیین صفت‌های width و height |
| INP | زیر ۲۰۰ میلی‌ثانیه | حداقل جاوااسکریپت مسدودکننده |

:::info تجربه عملی در جنگو:
ذخیره ابعاد واقعی تصاویر هنگام آپلود در مدل جنگو، محاسبه و رندر خودکار `width` و `height` را بسیار ساده می‌کند.
:::
""",
                "reading_time_minutes": 6,
                "is_featured": False,
                "is_editor_pick": True,
                "published_at": now - timedelta(days=5),
                "tags": ["core-web-vitals", "technical-seo"],
            },
            {
                "slug": "semantic-html-for-django",
                "title": "چرا HTML معنایی برای موتورهای جستجو و قالب‌های جنگو حیاتی است؟",
                "subtitle": (
                    "کاربرد صحیح تگ‌های main، article، time و nav در خزش بهتر گوگل "
                    "و ساختار تمیز تمپلیت‌های Django."
                ),
                "category": categories["django-backend"],
                "cover_static_fallback": "images/post-semantic-html.svg",
                "cover_alt": "کاربرد تگ‌های معنایی HTML5 در قالب‌های جنگو",
                "cover_caption": "معماری تمیز تگ‌های معنایی در سیستم قالب‌بندی جنگو.",
                "content": """## تفکیک ساختار صفحه با تگ‌های استاندارد

بسیاری از قالب‌ها تمام بخش‌ها را داخل `<div>` های تو در تو می‌ریزند؛ در حالی که تگ‌های `<main>`، `<article>`، `<aside>` و `<nav>` معنای دقیق هر بخش را به موتور جستجو و صفحه‌خوان‌ها اعلام می‌کنند.

```html title="templates/blog/base.html"
<main id="main-content" class="page-main">
  {% block content %}{% endblock %}
</main>
```

> کدی که معنا داشته باشد، هم نگهداری آن در تیم ساده‌تر است و هم در سئو عملکرد پایدارتری دارد.
>
> — یادداشت‌های مهندسی وب
""",
                "reading_time_minutes": 4,
                "is_featured": False,
                "is_editor_pick": False,
                "published_at": now - timedelta(days=9),
                "tags": ["html5", "django", "technical-seo"],
            },
            {
                "slug": "persian-typography-dark-mode",
                "title": "اصول تایپوگرافی خوانا در تم تاریک برای وبلاگ‌های فارسی",
                "subtitle": (
                    "انتخاب کنتراست صحیح بین متن و پس‌زمینه تیره، عرض ستون مطالعه "
                    "و ارتفاع خط استاندارد برای خوانایی طولانی‌مدت."
                ),
                "category": categories["ui-typography"],
                "cover_static_fallback": "images/post-typography.svg",
                "cover_alt": "تایپوگرافی استاندارد فارسی در تم دارک",
                "cover_caption": "کنتراست متعادل و فاصله خطوط مناسب در متون فارسی تم تیره.",
                "content": """## چرا سفید خالص روی مشکی خالص آزاردهنده است؟

استفاده از رنگ `#ffffff` روی `#000000` در متون طولانی باعث خستگی چشم می‌شود. ترکیب خاکستری-سرمه‌ای عمیق (`#080c10`) همراه با متن `#f1f5f9` و `#cbd5e1` کنتراستی چشم‌نواز و استاندارد ایجاد می‌کند.

:::note قاعده طلایی عرض ستون مطالعه:
محدود کردن عرض ستون متن مقاله به حدود `44rem` باعث می‌شود چشم خواننده بین خطوط گم نشود.
:::
""",
                "reading_time_minutes": 5,
                "is_featured": False,
                "is_editor_pick": True,
                "published_at": now - timedelta(days=13),
                "tags": ["dark-theme", "html5"],
            },
            {
                "slug": "open-graph-checklist-telegram-x",
                "title": "چک‌لیست Open Graph برای پیش‌نمایش حرفه‌ای لینک در تلگرام و X",
                "subtitle": (
                    "نحوه تنظیم ابعاد تصویر شاخص، عنوان و توضیحات اختصاصی تا هنگام "
                    "اشتراک‌گذاری پست‌ها کارت پیش‌نمایش کامل نمایش داده شود."
                ),
                "category": categories["technical-seo"],
                "cover_static_fallback": "images/post-seo-guide.svg",
                "cover_alt": "تگ‌های Open Graph برای پیش‌نمایش در شبکه‌های اجتماعی",
                "cover_caption": "ساختار کامل متا تگ‌های Open Graph برای شبکه‌های اجتماعی.",
                "content": """## پیش‌نمایش جذاب هنگام اشتراک‌گذاری

وقتی کاربری لینک مقاله شما را در تلگرام، واتساپ یا لینکدین ارسال می‌کند، ربات‌های این شبکه‌ها تگ‌های `og:title`، `og:description` و `og:image` را می‌خوانند.

```html title="og-tags.html"
<meta property="og:type" content="article">
<meta property="og:title" content="عنوان جذاب مقاله">
<meta property="og:image" content="https://example.com/media/cover.png">
```
""",
                "reading_time_minutes": 4,
                "is_featured": False,
                "is_editor_pick": False,
                "published_at": now - timedelta(days=18),
                "tags": ["technical-seo", "schema"],
            },
            {
                "slug": "django-sqlite-optimization-guide",
                "title": "کوئری‌های بهینه در جنگو و کار با دیتابیس SQLite در وبلاگ‌های پرترافیک",
                "subtitle": (
                    "استفاده از select_related، prefetch_related و به‌روزرسانی اتمی شمارنده بازدیدها "
                    "با F() بدون قفل شدن دیتابیس SQLite."
                ),
                "category": categories["django-backend"],
                "cover_static_fallback": "images/post-semantic-html.svg",
                "cover_alt": "بهینه‌سازی کوئری در جنگو و SQLite",
                "cover_caption": "الگوی صحیح استفاده از F() و transaction.atomic در جنگو.",
                "content": """## جلوگیری از Race Condition در شمارنده بازدیدها

برای ثبت دقیق تعداد افرادی که یک مقاله را دیده‌اند یا خوانده‌اند، به جای خواندن عدد و جمع زدن در پایتون، از عبارت `F()` در ORM جنگو استفاده می‌کنیم.

```python title="blog/views.py"
Post.objects.filter(pk=post.pk).update(
    view_count=F("view_count") + 1,
    unique_view_count=F("unique_view_count") + 1,
)
```

:::info چرا SQLite برای وبلاگ عالی است؟
برای وبلاگ‌ها و ژورنال‌های محتوایی با کوئری‌های تمیز و ایندکس‌های مناسب، SQLite سرعت فوق‌العاده، بکاپ‌گیری تک‌فایلی و نگهداری بسیار ساده دارد.
:::
""",
                "reading_time_minutes": 5,
                "is_featured": False,
                "is_editor_pick": False,
                "published_at": now - timedelta(days=22),
                "tags": ["django", "core-web-vitals"],
            },
        ]

        created_count = 0
        for item in posts_data:
            tag_slugs = item.pop("tags")
            post, created = Post.objects.get_or_create(
                slug=item["slug"],
                defaults={
                    **item,
                    "author": author,
                    "status": Post.STATUS_PUBLISHED,
                },
            )
            if created:
                post.tags.set([tags[s] for s in tag_slugs if s in tags])
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {created_count} new posts created (total published: {Post.objects.filter(status='published').count()})."
            )
        )
