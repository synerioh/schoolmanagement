from django import forms
from django.contrib.auth import get_user_model

from .models import AcademicClass, StudentProfile, TeacherProfile, UserProfile


class BaseRegistrationForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    phone = forms.CharField(max_length=30, required=False)
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if get_user_model().objects.filter(username=email).exists() or get_user_model().objects.filter(email=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")
        if password and confirm_password and password != confirm_password:
            raise forms.ValidationError("Passwords do not match.")
        return cleaned_data

    def create_user(self, role):
        data = self.cleaned_data
        user = get_user_model().objects.create_user(
            username=data["email"],
            email=data["email"],
            password=data["password"],
            first_name=data["first_name"],
            last_name=data["last_name"],
            is_active=False,
        )
        UserProfile.objects.create(user=user, role=role, phone=data.get("phone", ""))
        return user


class StudentRegistrationForm(BaseRegistrationForm):
    registration_number = forms.CharField(max_length=40)
    gender = forms.ChoiceField(choices=StudentProfile.GENDER_CHOICES, required=False)

    def clean_registration_number(self):
        registration_number = self.cleaned_data["registration_number"].strip().upper()
        if StudentProfile.objects.filter(registration_number=registration_number).exists():
            raise forms.ValidationError("This registration number is already registered.")
        return registration_number

    def save(self):
        user = self.create_user(UserProfile.ROLE_STUDENT)
        StudentProfile.objects.create(
            user=user,
            registration_number=self.cleaned_data["registration_number"],
            gender=self.cleaned_data.get("gender", ""),
        )
        return user


class TeacherRegistrationForm(BaseRegistrationForm):
    staff_number = forms.CharField(max_length=40)
    department = forms.CharField(max_length=120, required=False)

    def clean_staff_number(self):
        staff_number = self.cleaned_data["staff_number"].strip().upper()
        if TeacherProfile.objects.filter(staff_number=staff_number).exists():
            raise forms.ValidationError("This staff number is already registered.")
        return staff_number

    def save(self):
        user = self.create_user(UserProfile.ROLE_TEACHER)
        TeacherProfile.objects.create(
            user=user,
            staff_number=self.cleaned_data["staff_number"],
            department=self.cleaned_data.get("department", ""),
        )
        return user


class EmailLoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)


class AcademicClassForm(forms.ModelForm):
    class Meta:
        model = AcademicClass
        fields = ("class_name", "class_code", "description", "teacher")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].queryset = get_user_model().objects.filter(
            profile__role=UserProfile.ROLE_TEACHER,
            is_active=True,
        ).order_by("first_name", "last_name", "email")
        self.fields["teacher"].required = False


class ProfileForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)
    phone = forms.CharField(max_length=30, required=False)
    department = forms.CharField(max_length=120, required=False)
    gender = forms.ChoiceField(choices=(("", "Select gender"),) + StudentProfile.GENDER_CHOICES, required=False)

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop("user")
        super().__init__(*args, **kwargs)
        if self.user.profile.role != UserProfile.ROLE_TEACHER:
            self.fields.pop("department")
        if self.user.profile.role != UserProfile.ROLE_STUDENT:
            self.fields.pop("gender")

    def save(self):
        user = self.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.save(update_fields=("first_name", "last_name"))
        user.profile.phone = self.cleaned_data.get("phone", "")
        user.profile.save(update_fields=("phone",))
        if hasattr(user, "teacher_profile") and "department" in self.cleaned_data:
            user.teacher_profile.department = self.cleaned_data.get("department", "")
            user.teacher_profile.save(update_fields=("department",))
        if hasattr(user, "student_profile") and "gender" in self.cleaned_data:
            user.student_profile.gender = self.cleaned_data.get("gender", "")
            user.student_profile.save(update_fields=("gender",))
        return user
