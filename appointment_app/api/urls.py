from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r"patients", views.PatientViewSet)
router.register(r"providers", views.ProviderViewSet)
router.register(r"appointments", views.AppointmentViewSet)
router.register(r"history", views.AppointmentHistoryViewSet)
router.register(r"notifications", views.NotificationViewSet)

urlpatterns = [
    path("", include(router.urls)),
]

app_name = "api"