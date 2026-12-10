from __future__ import annotations

from django.contrib.syndication.views import Feed
from django.utils.feedgenerator import Rss201rev2Feed

from .models import Post, SiteSettings


class LatestPostsFeed(Feed):
    feed_type = Rss201rev2Feed
    link = "/"

    def title(self) -> str:
        return SiteSettings.get_solo().site_name

    def description(self) -> str:
        return SiteSettings.get_solo().site_description

    def items(self):
        return (
            Post.objects.filter(status=Post.STATUS_PUBLISHED)
            .select_related("category", "author")
            .order_by("-published_at")[:20]
        )

    def item_title(self, item: Post) -> str:
        return item.title

    def item_description(self, item: Post) -> str:
        return item.effective_meta_description

    def item_pubdate(self, item: Post):
        return item.published_at or item.created_at

    def item_updateddate(self, item: Post):
        return item.updated_at

    def item_author_name(self, item: Post) -> str:
        return item.author.display_name

    def item_categories(self, item: Post):
        return [item.category.name]
