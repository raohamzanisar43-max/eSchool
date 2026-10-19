from django import forms
from django.contrib import admin

from . import models


class UserCreationForm(forms.ModelForm):
    password = forms.CharField(label='Password', widget=forms.PasswordInput)

    class Meta:
        model = models.User
        fields = ('email', 'name', 'staff_role', 'status')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class UserChangeForm(forms.ModelForm):
    class Meta:
        model = models.User
        fields = ('email', 'name', 'staff_role', 'status')


@admin.register(models.User)
class UserAdmin(admin.ModelAdmin):
    add_form = UserCreationForm
    form = UserChangeForm
    list_display = ('email', 'name', 'staff_role', 'status', 'created_at')
    list_filter = ('staff_role', 'status')
    search_fields = ('email', 'name')
    readonly_fields = ('password', 'created_at', 'sessions_revoked_at')
    add_fieldsets = ((None, {'fields': ('email', 'name', 'staff_role', 'status', 'password')}),)
    fieldsets = ((None, {'fields': ('email', 'name', 'staff_role', 'status', 'password', 'created_at', 'sessions_revoked_at')}),)

    def get_fieldsets(self, request, obj=None):
        return self.fieldsets if obj else self.add_fieldsets


@admin.register(models.AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('at', 'actor_type', 'actor_id', 'event', 'target_type', 'target_id')
    list_filter = ('actor_type', 'event')
    search_fields = ('actor_id', 'event', 'target_type', 'target_id')
    readonly_fields = tuple(field.name for field in models.AuditEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


_admin_models = (
    models.Organization, models.OrgContact, models.OrgRole, models.Membership,
    models.Product, models.Plan, models.PlanPrice, models.PolicyDocument,
    models.PolicyNotice, models.Order, models.OrderLine, models.Acceptance,
    models.Subscription, models.Invoice, models.Payment, models.PaymentEvent,
    models.Cancellation, models.RefundCase, models.RefundMessage,
    models.PrivacyRequest, models.Record, models.StoredFile, models.ExportJob,
    models.RetentionSchedule, models.LegalHold, models.DeletionRun, models.Ticket,
    models.TicketMessage, models.StaffAccessGrant, models.Integration,
    models.OrgIntegration, models.Feedback, models.EmailOutbox, models.Holiday,
)

for model in _admin_models:
    admin.site.register(model)
