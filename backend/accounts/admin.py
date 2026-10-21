from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "language", "has_phone", "privacy_accepted_at"]
    list_filter = ["language"]
    search_fields = ["user__username", "user__email"]
    readonly_fields = ["user", "privacy_accepted_at"]

    @admin.display(description="teléfono", boolean=True)
    def has_phone(self, profile):
        return bool(profile.phone)  # the number itself is not listed: it is personal data
