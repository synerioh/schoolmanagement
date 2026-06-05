from django.contrib import admin
from .models import AcademicClass, Enrollment, Student, StudentProfile, TeacherProfile, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "phone", "created_at")
    list_filter = ("role", "created_at")
    search_fields = ("user__email", "user__first_name", "user__last_name", "phone")


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "registration_number", "gender", "created_at")
    search_fields = ("user__email", "registration_number")


@admin.register(TeacherProfile)
class TeacherProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "staff_number", "department", "created_at")
    search_fields = ("user__email", "staff_number", "department")


@admin.register(AcademicClass)
class AcademicClassAdmin(admin.ModelAdmin):
    list_display = ("class_code", "class_name", "teacher", "created_at")
    list_filter = ("created_at",)
    search_fields = ("class_code", "class_name", "teacher__email")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "academic_class", "enrolled_at")
    list_filter = ("enrolled_at",)
    search_fields = ("student__email", "academic_class__class_code", "academic_class__class_name")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('name', 'age', 'grade')
    search_fields = ('name', 'grade')
