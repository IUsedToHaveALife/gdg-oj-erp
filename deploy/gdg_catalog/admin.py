from django.contrib import admin
from judge.admin.problem import ProblemAdmin
from judge.models import Problem

from .models import ProblemMetadata, Tag


class ProblemMetadataInline(admin.StackedInline):
    model = ProblemMetadata
    filter_horizontal = ('tags',)


class CatalogProblemAdmin(ProblemAdmin):
    inlines = [*ProblemAdmin.inlines, ProblemMetadataInline]


admin.site.unregister(Problem)
admin.site.register(Problem, CatalogProblemAdmin)
admin.site.register(Tag)
