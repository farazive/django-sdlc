from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AppUserForm
from .models import AppUser
from .services import UserAuditLogger


def index(request):
    users = AppUser.objects.all()[:20]
    return render(request, "hello/index.html", {"users": users})


def user_edit(request, pk):
    user = get_object_or_404(AppUser, pk=pk)

    if request.method == "POST":
        form = AppUserForm(request.POST, instance=user)
        if form.is_valid():
            changed_fields = form.changed_data
            form.save()
            UserAuditLogger().log_edit(user, changed_fields)
            messages.success(request, f"Saved changes to {user.username}.")
            return redirect("index")
    else:
        form = AppUserForm(instance=user)

    return render(request, "hello/user_edit.html", {"form": form, "user": user})
