from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('verify-email/<str:token>/', views.verify_email_view, name='verify_email'),
    path('resend-email-verification/', views.resend_email_verification_view, name='resend_email_verification'),
    path('verify-sms/', views.verify_sms_view, name='verify_sms'),
    path('dashboard/', views.dashboard_redirect_view, name='dashboard'),
    path('dashboard/customer/', views.CustomerDashboardView.as_view(), name='customer_dashboard'),
    path('dashboard/manager/', views.ManagerDashboardView.as_view(), name='manager_dashboard'),
]
