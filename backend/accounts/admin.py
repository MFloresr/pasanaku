from django.contrib import admin

from .models import Profile, SocialAccount


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "language", "has_phone", "privacy_accepted_at"]
    list_filter = ["language"]
    search_fields = ["user__username", "user__email"]
    readonly_fields = ["user", "privacy_accepted_at"]

    @admin.display(description="teléfono", boolean=True)
    def has_phone(self, profile):
        return bool(profile.phone)  # the number itself is not listed: it is personal data


@admin.register(SocialAccount)
class SocialAccountAdmin(admin.ModelAdmin):
    list_display = ["user", "provider", "created_at"]
    list_filter = ["provider"]
    search_fields = ["user__username", "user__email"]
    readonly_fields = ["user", "provider", "provider_uid", "created_at"]

    def has_add_permission(self, request):
        return False  # only the person, signing in with the provider, can link an account
