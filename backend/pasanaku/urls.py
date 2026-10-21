from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import push_views, views

router = DefaultRouter()
router.register("groups", views.GroupViewSet, basename="group")
router.register("rounds", views.RoundViewSet, basename="round")
router.register("contributions", views.ContributionViewSet, basename="contribution")

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("push/public-key/", push_views.PushKeyView.as_view(), name="push-key"),
    path("push/subscribe/", push_views.PushSubscribeView.as_view(), name="push-subscribe"),
    path("push/unsubscribe/", push_views.PushUnsubscribeView.as_view(), name="push-unsubscribe"),
    path("push/devices/", push_views.PushDevicesView.as_view(), name="push-devices"),
    path("push/test/", push_views.PushTestView.as_view(), name="push-test"),
    path("", include(router.urls)),
]
