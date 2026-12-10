from django.utils.functional import cached_property
from judge.views.problem import ProblemList, RandomProblem

from .models import DIFFICULTIES, LEVELS, Tag


class CatalogFilters:
    # The problem bank always displays the problem type next to its tags.
    def setup_problem_list(self, request):
        super().setup_problem_list(request)
        self.show_types = True
        self.all_sorts.add('type')

    @cached_property
    def catalog_filters(self):
        query = self.request.GET
        level = query.get('level', '')
        difficulty = query.get('difficulty', '')
        return {
            'level': level if level in dict(LEVELS) else '',
            'difficulty': int(difficulty) if difficulty in {str(key) for key, _ in DIFFICULTIES} else None,
            'tag': query.get('tag', '')[:12],
        }

    def get_normal_queryset(self):
        queryset = super().get_normal_queryset().select_related('gdg_metadata').prefetch_related('gdg_metadata__tags')
        choices = self.catalog_filters
        if choices['level']:
            queryset = queryset.filter(gdg_metadata__level=choices['level'])
        if choices['difficulty'] is not None:
            queryset = queryset.filter(gdg_metadata__difficulty=choices['difficulty'])
        if choices['tag']:
            queryset = queryset.filter(gdg_metadata__tags__code=choices['tag'])
        return queryset


class CatalogList(CatalogFilters, ProblemList):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not self.in_contest:
            choices = self.catalog_filters
            context['catalog_fields'] = [
                ('category', 'Danh mục', context['categories'].values_list('id', 'full_name'), self.category),
                ('level', 'Mức độ nhận thức', LEVELS, choices['level']),
                ('difficulty', 'Độ khó', DIFFICULTIES, choices['difficulty']),
                ('tag', 'Tag', Tag.objects.values_list('code', 'label'), choices['tag']),
                ('type', 'Dạng bài', context['problem_types'].values_list('id', 'full_name'),
                 self.selected_types[0] if self.selected_types else None),
            ]
            context.update(catalog_point_start=self.point_start, catalog_point_end=self.point_end)
        return context


class CatalogRandom(CatalogFilters, RandomProblem):
    pass
