from django.shortcuts import render, redirect, get_object_or_404
from .models import Student

def home(request):
    return render(request, 'students/home.html')

def student_list(request):
    students = Student.objects.all()
    return render(request, 'students/student_list.html', {'students': students})

def student_detail(request, pk):
    student = get_object_or_404(Student, pk=pk)
    return render(request, 'students/student_detail.html', {'student': student})

def add_student(request):
    error = None
    if request.method == "POST":
        name = request.POST.get('name', '').strip()
        age = request.POST.get('age', '').strip()
        grade = request.POST.get('grade', '').strip()
        if not name or not age or not grade:
            error = 'Please fill out all fields.'
        else:
            Student.objects.create(name=name, age=int(age), grade=grade)
            return redirect('student_list')
    return render(request, 'students/add_student.html', {'error': error})

def edit_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    error = None
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        age = request.POST.get('age', '').strip()
        grade = request.POST.get('grade', '').strip()
        if not name or not age or not grade:
            error = 'Please fill out all fields.'
        else:
            student.name = name
            student.age = int(age)
            student.grade = grade
            student.save()
            return redirect('student_detail', pk=student.pk)
    return render(request, 'students/edit_student.html', {'student': student, 'error': error})

def delete_student(request, pk):
    student = get_object_or_404(Student, pk=pk)
    if request.method == 'POST':
        student.delete()
        return redirect('student_list')
    return render(request, 'students/student_confirm_delete.html', {'student': student})
