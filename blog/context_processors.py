from __future__ import annotations

from .models import Post, SiteSettings


def site_context(request):
    """Provide global site settings and spotlight post link for navigation."""
    settings_obj = SiteSettings.get_solo()
    spotlight_nav_post = (
        Post.objects.filter(status=Post.STATUS_PUBLISHED)
        .order_by("-is_featured", "-published_at")
        .only("slug", "title")
        .first()
    )
    return {
        "site_settings": settings_obj,
        "spotlight_nav_post": spotlight_nav_post,
    }
