from django.contrib import admin

from .models import ActivityLog, Contribution, Group, Membership, Round

for model in (Group, Membership, Round, Contribution, ActivityLog):
    admin.site.register(model)
