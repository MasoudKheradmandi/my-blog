from django.urls import path

from . import views
from .feeds import LatestPostsFeed

app_name = "blog"

urlpatterns = [
    path("", views.post_list, name="home"),
    path("category/<str:category_slug>/", views.post_list, name="category_posts"),
    path("tag/<str:tag_slug>/", views.post_list, name="tag_posts"),
    path("posts/<str:slug>/", views.post_detail, name="post_detail"),
    path("posts/<str:slug>/track-read/", views.track_post_read, name="track_post_read"),
    path("feed/", LatestPostsFeed(), name="rss_feed"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap_xml"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    # Editorial Dashboard & Studio
    path("dashboard/login/", views.dashboard_login, name="dashboard_login"),
    path("dashboard/logout/", views.dashboard_logout, name="dashboard_logout"),
    path("dashboard/", views.dashboard_home, name="dashboard_home"),
    path("dashboard/posts/new/", views.dashboard_post_create, name="dashboard_post_create"),
    path("dashboard/posts/<int:pk>/edit/", views.dashboard_post_edit, name="dashboard_post_edit"),
    path(
        "dashboard/posts/<int:pk>/toggle/",
        views.dashboard_post_toggle_status,
        name="dashboard_post_toggle_status",
    ),
    path(
        "dashboard/posts/<int:pk>/delete/",
        views.dashboard_post_delete,
        name="dashboard_post_delete",
    ),
    path("dashboard/categories/", views.dashboard_categories, name="dashboard_categories"),
    path("dashboard/api/preview/", views.api_preview, name="api_preview"),
    path("dashboard/api/upload-media/", views.api_upload_media, name="api_upload_media"),
]
