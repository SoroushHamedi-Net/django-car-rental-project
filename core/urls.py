from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('cookies/accept/', views.accept_cookies_view, name='accept_cookies'),
]
