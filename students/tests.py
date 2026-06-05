import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import AcademicClass, Enrollment, StudentProfile, UserProfile


class StudentManagementTests(TestCase):
    def create_user(self, email, role, password="Passw0rd!"):
        user = get_user_model().objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name="Test",
            last_name=role.title(),
            is_active=True,
        )
        UserProfile.objects.create(user=user, role=role)
        return user

    def test_student_registration_creates_inactive_account(self):
        response = self.client.post(
            reverse("register_student"),
            {
                "first_name": "Asha",
                "last_name": "Nuru",
                "email": "asha@example.com",
                "phone": "0712000000",
                "password": "StrongPass123",
                "confirm_password": "StrongPass123",
                "registration_number": "DIT-001",
                "gender": "female",
            },
        )

        self.assertRedirects(response, reverse("login"))
        user = get_user_model().objects.get(email="asha@example.com")
        self.assertFalse(user.is_active)
        self.assertEqual(user.profile.role, UserProfile.ROLE_STUDENT)
        self.assertEqual(user.student_profile.registration_number, "DIT-001")

    def test_admin_can_activate_pending_account(self):
        admin = self.create_user("admin2@example.com", UserProfile.ROLE_ADMIN)
        admin.is_staff = True
        admin.save(update_fields=("is_staff",))
        student = get_user_model().objects.create_user(
            username="pending@example.com",
            email="pending@example.com",
            password="Passw0rd!",
            is_active=False,
        )
        UserProfile.objects.create(user=student, role=UserProfile.ROLE_STUDENT)
        StudentProfile.objects.create(user=student, registration_number="DIT-002")

        self.client.force_login(admin)
        response = self.client.post(reverse("activate_user", args=[student.pk]))

        self.assertRedirects(response, reverse("user_management"))
        student.refresh_from_db()
        self.assertTrue(student.is_active)

    def test_student_can_enroll_and_cannot_duplicate_enrollment(self):
        teacher = self.create_user("teacher@example.com", UserProfile.ROLE_TEACHER)
        student = self.create_user("student@example.com", UserProfile.ROLE_STUDENT)
        academic_class = AcademicClass.objects.create(
            class_name="Computer Networks",
            class_code="CN101",
            teacher=teacher,
        )

        self.client.force_login(student)
        self.client.post(reverse("enroll_class", args=[academic_class.pk]))
        self.client.post(reverse("enroll_class", args=[academic_class.pk]))

        self.assertEqual(Enrollment.objects.filter(student=student, academic_class=academic_class).count(), 1)

    def test_api_login_returns_access_token_for_active_user(self):
        self.create_user("api-student@example.com", UserProfile.ROLE_STUDENT, password="Passw0rd!")

        response = self.client.post(
            reverse("api_login"),
            data=json.dumps({"email": "api-student@example.com", "password": "Passw0rd!"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())
