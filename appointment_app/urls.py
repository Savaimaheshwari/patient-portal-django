from django.urls import path
from . import views

urlpatterns = [
    # Role switcher
    path("", views.RoleSelectView.as_view(), name="role_select"),

    # Patient URLs
    path("patient/<int:patient_id>/", views.PatientAppointmentListView.as_view(),
         name="patient_list"),
    path("patient/<int:patient_id>/request/", views.PatientRequestView.as_view(),
         name="patient_request"),
    path("patient/<int:patient_id>/cancel/<int:appointment_id>/", views.PatientCancelView.as_view(),
         name="patient_cancel"),

    # Provider URLs
    path("provider/<int:provider_id>/", views.ProviderAppointmentListView.as_view(),
         name="provider_list"),
    path("provider/<int:provider_id>/confirm/<int:appointment_id>/",
         views.ProviderConfirmView.as_view(),
         name="provider_confirm"),
    path("provider/<int:provider_id>/reschedule/<int:appointment_id>/",
         views.ProviderRescheduleView.as_view(),
         name="provider_reschedule"),
]