import base64
import hashlib
import hmac
import json
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from .forms import AcademicClassForm, EmailLoginForm, ProfileForm, StudentRegistrationForm, TeacherRegistrationForm
from .models import AcademicClass, Enrollment, Student, UserProfile


def get_role(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser or user.is_staff:
        return UserProfile.ROLE_ADMIN
    return getattr(getattr(user, "profile", None), "role", None)


def is_admin(user):
    return user.is_authenticated and get_role(user) == UserProfile.ROLE_ADMIN


def is_teacher(user):
    return user.is_authenticated and get_role(user) == UserProfile.ROLE_TEACHER


def is_student(user):
    return user.is_authenticated and get_role(user) == UserProfile.ROLE_STUDENT


def require_role(*roles):
    def decorator(view_func):
        @login_required
        def wrapper(request, *args, **kwargs):
            if get_role(request.user) not in roles:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def _base64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _base64url_decode(value):
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode((value + padding).encode("ascii"))


def create_access_token(user):
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "user_id": user.id,
        "email": user.email,
        "role": get_role(user),
        "exp": int((timezone.now() + timedelta(hours=8)).timestamp()),
    }
    signing_input = ".".join(
        (
            _base64url(json.dumps(header, separators=(",", ":")).encode("utf-8")),
            _base64url(json.dumps(payload, separators=(",", ":")).encode("utf-8")),
        )
    )
    signature = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_base64url(signature)}"


def user_from_token(request):
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, JsonResponse({"detail": "Authentication credentials were not provided."}, status=401)
    token = auth_header.removeprefix("Bearer ").strip()
    try:
        header_part, payload_part, signature_part = token.split(".")
        signing_input = f"{header_part}.{payload_part}"
        expected_signature = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            signing_input.encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(_base64url(expected_signature), signature_part):
            return None, JsonResponse({"detail": "Invalid token."}, status=401)
        payload = json.loads(_base64url_decode(payload_part))
        if payload["exp"] < int(timezone.now().timestamp()):
            return None, JsonResponse({"detail": "Token has expired."}, status=401)
        user = get_user_model().objects.select_related("profile").get(pk=payload["user_id"], is_active=True)
    except Exception:
        return None, JsonResponse({"detail": "Invalid token."}, status=401)
    return user, None


def json_body(request):
    if not request.body:
        return {}
    return json.loads(request.body.decode("utf-8"))


def user_payload(user):
    return {
        "id": user.id,
        "name": user.get_full_name() or user.email,
        "email": user.email,
        "role": get_role(user),
        "is_active": user.is_active,
        "phone": getattr(getattr(user, "profile", None), "phone", ""),
    }


def class_payload(academic_class, user=None):
    payload = {
        "id": academic_class.id,
        "class_name": academic_class.class_name,
        "class_code": academic_class.class_code,
        "description": academic_class.description,
        "teacher": user_payload(academic_class.teacher) if academic_class.teacher else None,
        "enrollment_count": academic_class.enrollments.count(),
    }
    if user and is_student(user):
        payload["is_enrolled"] = academic_class.enrollments.filter(student=user).exists()
    return payload


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "students/home.html")


def register_student(request):
    form = StudentRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Student account created. An administrator must activate it before login.")
        return redirect("login")
    return render(request, "students/register.html", {"form": form, "title": "Student Registration"})


def register_teacher(request):
    form = TeacherRegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Teacher account created. An administrator must activate it before login.")
        return redirect("login")
    return render(request, "students/register.html", {"form": form, "title": "Teacher Registration"})


def login_view(request):
    form = EmailLoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        user = authenticate(request, username=email, password=form.cleaned_data["password"])
        if user is None:
            inactive_user = get_user_model().objects.filter(username=email, is_active=False).first()
            if inactive_user:
                messages.error(request, "Your account is awaiting administrator activation.")
            else:
                messages.error(request, "Invalid email or password.")
        else:
            login(request, user)
            return redirect("dashboard")
    return render(request, "students/login.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("home")


@login_required
def dashboard(request):
    role = get_role(request.user)
    if role == UserProfile.ROLE_ADMIN:
        stats = {
            "students": UserProfile.objects.filter(role=UserProfile.ROLE_STUDENT).count(),
            "teachers": UserProfile.objects.filter(role=UserProfile.ROLE_TEACHER).count(),
            "classes": AcademicClass.objects.count(),
            "enrollments": Enrollment.objects.count(),
            "pending": get_user_model().objects.filter(is_active=False).count(),
            "active": get_user_model().objects.filter(is_active=True).count(),
        }
        pending_users = get_user_model().objects.filter(is_active=False).select_related("profile").order_by("-date_joined")[:8]
        return render(request, "students/dashboard_admin.html", {"stats": stats, "pending_users": pending_users})
    if role == UserProfile.ROLE_TEACHER:
        classes = AcademicClass.objects.filter(teacher=request.user).annotate(total_students=Count("enrollments"))
        total_students = Enrollment.objects.filter(academic_class__teacher=request.user).values("student").distinct().count()
        return render(
            request,
            "students/dashboard_teacher.html",
            {"classes": classes, "total_students": total_students},
        )
    enrolled_classes = AcademicClass.objects.filter(enrollments__student=request.user)
    available_classes = AcademicClass.objects.exclude(enrollments__student=request.user)
    return render(
        request,
        "students/dashboard_student.html",
        {"enrolled_classes": enrolled_classes, "available_classes": available_classes},
    )


@require_role(UserProfile.ROLE_ADMIN)
def user_management(request):
    query = request.GET.get("q", "").strip()
    role = request.GET.get("role", "").strip()
    users = get_user_model().objects.select_related("profile").order_by("is_active", "email")
    if query:
        users = users.filter(
            Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(profile__phone__icontains=query)
        )
    if role:
        users = users.filter(profile__role=role)
    return render(
        request,
        "students/user_management.html",
        {"users": users, "query": query, "role_filter": role, "roles": UserProfile.ROLE_CHOICES},
    )


@require_POST
@require_role(UserProfile.ROLE_ADMIN)
def activate_user(request, pk):
    user = get_object_or_404(get_user_model(), pk=pk)
    user.is_active = True
    user.save(update_fields=("is_active",))
    messages.success(request, f"{user.email} has been activated.")
    return redirect(request.POST.get("next") or "user_management")


@require_POST
@require_role(UserProfile.ROLE_ADMIN)
def deactivate_user(request, pk):
    user = get_object_or_404(get_user_model(), pk=pk)
    if user == request.user:
        messages.error(request, "You cannot deactivate your own account.")
    else:
        user.is_active = False
        user.save(update_fields=("is_active",))
        messages.success(request, f"{user.email} has been deactivated.")
    return redirect(request.POST.get("next") or "user_management")


@login_required
def class_list(request):
    role = get_role(request.user)
    classes = AcademicClass.objects.select_related("teacher").annotate(total_students=Count("enrollments"))
    enrolled_ids = set()
    if role == UserProfile.ROLE_TEACHER:
        classes = classes.filter(teacher=request.user)
    elif role == UserProfile.ROLE_STUDENT:
        enrolled_ids = set(Enrollment.objects.filter(student=request.user).values_list("academic_class_id", flat=True))
    elif role != UserProfile.ROLE_ADMIN:
        raise PermissionDenied
    return render(request, "students/class_list.html", {"classes": classes, "enrolled_ids": enrolled_ids})


@require_role(UserProfile.ROLE_ADMIN)
def class_create(request):
    form = AcademicClassForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Class created.")
        return redirect("class_list")
    return render(request, "students/class_form.html", {"form": form, "title": "Create Class"})


@require_role(UserProfile.ROLE_ADMIN)
def class_update(request, pk):
    academic_class = get_object_or_404(AcademicClass, pk=pk)
    form = AcademicClassForm(request.POST or None, instance=academic_class)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Class updated.")
        return redirect("class_detail", pk=academic_class.pk)
    return render(request, "students/class_form.html", {"form": form, "title": "Edit Class"})


@require_role(UserProfile.ROLE_ADMIN)
def class_delete(request, pk):
    academic_class = get_object_or_404(AcademicClass, pk=pk)
    if request.method == "POST":
        academic_class.delete()
        messages.success(request, "Class deleted.")
        return redirect("class_list")
    return render(request, "students/class_confirm_delete.html", {"academic_class": academic_class})


@login_required
def class_detail(request, pk):
    academic_class = get_object_or_404(AcademicClass.objects.select_related("teacher"), pk=pk)
    role = get_role(request.user)
    if role == UserProfile.ROLE_TEACHER and academic_class.teacher_id != request.user.id:
        raise PermissionDenied
    enrollments = academic_class.enrollments.select_related("student", "student__profile")
    is_enrolled = enrollments.filter(student=request.user).exists() if role == UserProfile.ROLE_STUDENT else False
    return render(
        request,
        "students/class_detail.html",
        {"academic_class": academic_class, "enrollments": enrollments, "is_enrolled": is_enrolled},
    )


@require_POST
@require_role(UserProfile.ROLE_STUDENT)
def enroll_class(request, pk):
    academic_class = get_object_or_404(AcademicClass, pk=pk)
    _, created = Enrollment.objects.get_or_create(student=request.user, academic_class=academic_class)
    if created:
        messages.success(request, f"You enrolled in {academic_class.class_code}.")
    else:
        messages.info(request, "You are already enrolled in this class.")
    return redirect(request.POST.get("next") or "class_list")


@require_POST
@require_role(UserProfile.ROLE_STUDENT)
def drop_class(request, pk):
    enrollment = get_object_or_404(Enrollment, academic_class_id=pk, student=request.user)
    class_code = enrollment.academic_class.class_code
    enrollment.delete()
    messages.success(request, f"You dropped {class_code}.")
    return redirect(request.POST.get("next") or "class_list")


@login_required
def profile(request):
    initial = {
        "first_name": request.user.first_name,
        "last_name": request.user.last_name,
        "phone": request.user.profile.phone,
    }
    if hasattr(request.user, "teacher_profile"):
        initial["department"] = request.user.teacher_profile.department
    if hasattr(request.user, "student_profile"):
        initial["gender"] = request.user.student_profile.gender
    form = ProfileForm(request.POST or None, user=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile")
    return render(request, "students/profile.html", {"form": form})


def student_list(request):
    students = Student.objects.all()
    return render(request, "students/student_list.html", {"students": students})


def student_detail(request, pk):
    student = get_object_or_404(Student, pk=pk)
    return render(request, "students/student_detail.html", {"student": student})


def add_student(request):
    error = None
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        age = request.POST.get("age", "").strip()
        grade = request.POST.get("grade", "").strip()
        if not name or not age or not grade:
            error = "Please fill out all fields."
        else:
            Student.objects.create(name=name, age=int(age), grade=grade)
            return redirect("student_list")
    return render(request, "students/add_student.html", {"error": error})


def edit_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    error = None
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        age = request.POST.get("age", "").strip()
        grade = request.POST.get("grade", "").strip()
        if not name or not age or not grade:
            error = "Please fill out all fields."
        else:
            student.name = name
            student.age = int(age)
            student.grade = grade
            student.save()
            return redirect("student_detail", pk=student.pk)
    return render(request, "students/edit_student.html", {"student": student, "error": error})


def delete_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == "POST":
        student.delete()
        return redirect("student_list")
    return render(request, "students/student_confirm_delete.html", {"student": student})


@csrf_exempt
@require_http_methods(["POST"])
def api_register_student(request):
    try:
        data = json_body(request)
        form = StudentRegistrationForm(data)
        if form.is_valid():
            user = form.save()
            return JsonResponse({"user": user_payload(user), "detail": "Account created and awaiting activation."}, status=201)
        return JsonResponse({"errors": form.errors}, status=400)
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
def api_register_teacher(request):
    try:
        data = json_body(request)
        form = TeacherRegistrationForm(data)
        if form.is_valid():
            user = form.save()
            return JsonResponse({"user": user_payload(user), "detail": "Account created and awaiting activation."}, status=201)
        return JsonResponse({"errors": form.errors}, status=400)
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
def api_login(request):
    try:
        data = json_body(request)
        email = data.get("email", "").lower()
        password = data.get("password", "")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)
    user = authenticate(request, username=email, password=password)
    if user is None:
        return JsonResponse({"detail": "Invalid credentials or inactive account."}, status=401)
    return JsonResponse({"access": create_access_token(user), "user": user_payload(user)})


@csrf_exempt
@require_http_methods(["POST"])
def api_logout(request):
    return JsonResponse({"detail": "Token logout is handled client-side by deleting the token."})


@csrf_exempt
@require_http_methods(["GET"])
def api_admin_students(request):
    user, error = user_from_token(request)
    if error:
        return error
    if not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    users = get_user_model().objects.filter(profile__role=UserProfile.ROLE_STUDENT).select_related("profile")
    return JsonResponse({"students": [user_payload(item) for item in users]})


@csrf_exempt
@require_http_methods(["GET"])
def api_admin_teachers(request):
    user, error = user_from_token(request)
    if error:
        return error
    if not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    users = get_user_model().objects.filter(profile__role=UserProfile.ROLE_TEACHER).select_related("profile")
    return JsonResponse({"teachers": [user_payload(item) for item in users]})


@csrf_exempt
@require_http_methods(["GET"])
def api_pending_users(request):
    user, error = user_from_token(request)
    if error:
        return error
    if not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    users = get_user_model().objects.filter(is_active=False).select_related("profile")
    return JsonResponse({"pending_users": [user_payload(item) for item in users]})


@csrf_exempt
@require_http_methods(["PATCH"])
def api_set_user_active(request, pk, active):
    user, error = user_from_token(request)
    if error:
        return error
    if not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    target = get_object_or_404(get_user_model(), pk=pk)
    if target == user and not active:
        return JsonResponse({"detail": "You cannot deactivate your own account."}, status=400)
    target.is_active = active
    target.save(update_fields=("is_active",))
    return JsonResponse({"user": user_payload(target)})


@csrf_exempt
@require_http_methods(["GET", "POST"])
def api_classes(request):
    user, error = user_from_token(request)
    if error:
        return error
    if request.method == "GET":
        classes = AcademicClass.objects.select_related("teacher")
        if is_teacher(user):
            classes = classes.filter(teacher=user)
        return JsonResponse({"classes": [class_payload(item, user) for item in classes]})
    if not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    try:
        data = json_body(request)
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)
    teacher = None
    if data.get("teacher_id"):
        teacher = get_object_or_404(get_user_model(), pk=data["teacher_id"], profile__role=UserProfile.ROLE_TEACHER)
    academic_class = AcademicClass.objects.create(
        class_name=data.get("class_name", ""),
        class_code=data.get("class_code", ""),
        description=data.get("description", ""),
        teacher=teacher,
    )
    return JsonResponse({"class": class_payload(academic_class, user)}, status=201)


@csrf_exempt
@require_http_methods(["PUT", "DELETE"])
def api_class_detail(request, pk):
    user, error = user_from_token(request)
    if error:
        return error
    if not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    academic_class = get_object_or_404(AcademicClass, pk=pk)
    if request.method == "DELETE":
        academic_class.delete()
        return JsonResponse({"detail": "Class deleted."})
    try:
        data = json_body(request)
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)
    for field in ("class_name", "class_code", "description"):
        if field in data:
            setattr(academic_class, field, data[field])
    if "teacher_id" in data:
        academic_class.teacher = (
            get_object_or_404(get_user_model(), pk=data["teacher_id"], profile__role=UserProfile.ROLE_TEACHER)
            if data["teacher_id"]
            else None
        )
    academic_class.save()
    return JsonResponse({"class": class_payload(academic_class, user)})


@csrf_exempt
@require_http_methods(["POST"])
def api_enrollments(request):
    user, error = user_from_token(request)
    if error:
        return error
    if not is_student(user):
        return JsonResponse({"detail": "Only students can enroll."}, status=403)
    try:
        data = json_body(request)
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)
    academic_class = get_object_or_404(AcademicClass, pk=data.get("class_id"))
    enrollment, created = Enrollment.objects.get_or_create(student=user, academic_class=academic_class)
    status = 201 if created else 200
    return JsonResponse({"enrollment_id": enrollment.id, "class": class_payload(academic_class, user)}, status=status)


@csrf_exempt
@require_http_methods(["DELETE"])
def api_delete_enrollment(request, pk):
    user, error = user_from_token(request)
    if error:
        return error
    enrollment = get_object_or_404(Enrollment, pk=pk)
    if enrollment.student != user and not is_admin(user):
        return JsonResponse({"detail": "Forbidden."}, status=403)
    enrollment.delete()
    return JsonResponse({"detail": "Enrollment deleted."})


@csrf_exempt
@require_http_methods(["GET"])
def api_my_classes(request):
    user, error = user_from_token(request)
    if error:
        return error
    if is_student(user):
        classes = AcademicClass.objects.filter(enrollments__student=user).select_related("teacher")
    elif is_teacher(user):
        classes = AcademicClass.objects.filter(teacher=user).select_related("teacher")
    else:
        classes = AcademicClass.objects.select_related("teacher")
    return JsonResponse({"classes": [class_payload(item, user) for item in classes]})
