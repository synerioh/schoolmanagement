"""
URL configuration for student_system project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from students import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('register/student/', views.register_student, name='register_student'),
    path('register/teacher/', views.register_teacher, name='register_teacher'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('accounts/', views.user_management, name='user_management'),
    path('accounts/<int:pk>/activate/', views.activate_user, name='activate_user'),
    path('accounts/<int:pk>/deactivate/', views.deactivate_user, name='deactivate_user'),
    path('classes/', views.class_list, name='class_list'),
    path('classes/create/', views.class_create, name='class_create'),
    path('classes/<int:pk>/', views.class_detail, name='class_detail'),
    path('classes/<int:pk>/edit/', views.class_update, name='class_update'),
    path('classes/<int:pk>/delete/', views.class_delete, name='class_delete'),
    path('classes/<int:pk>/enroll/', views.enroll_class, name='enroll_class'),
    path('classes/<int:pk>/drop/', views.drop_class, name='drop_class'),
    path('profile/', views.profile, name='profile'),
    path('students/', views.student_list, name='student_list'),
    path('add/', views.add_student, name='add_student'),
    path('student/<int:pk>/', views.student_detail, name='student_detail'),
    path('student/<int:pk>/edit/', views.edit_student, name='edit_student'),
    path('student/<int:pk>/delete/', views.delete_student, name='delete_student'),
    path('api/auth/register/student', views.api_register_student, name='api_register_student'),
    path('api/auth/register/teacher', views.api_register_teacher, name='api_register_teacher'),
    path('api/auth/login', views.api_login, name='api_login'),
    path('api/auth/logout', views.api_logout, name='api_logout'),
    path('api/admin/students', views.api_admin_students, name='api_admin_students'),
    path('api/admin/teachers', views.api_admin_teachers, name='api_admin_teachers'),
    path('api/admin/pending-users', views.api_pending_users, name='api_pending_users'),
    path('api/admin/users/<int:pk>/activate', views.api_set_user_active, {"active": True}, name='api_activate_user'),
    path('api/admin/users/<int:pk>/deactivate', views.api_set_user_active, {"active": False}, name='api_deactivate_user'),
    path('api/classes', views.api_classes, name='api_classes'),
    path('api/classes/<int:pk>', views.api_class_detail, name='api_class_detail'),
    path('api/enrollments', views.api_enrollments, name='api_enrollments'),
    path('api/enrollments/<int:pk>', views.api_delete_enrollment, name='api_delete_enrollment'),
    path('api/enrollments/my-classes', views.api_my_classes, name='api_my_classes'),
]
