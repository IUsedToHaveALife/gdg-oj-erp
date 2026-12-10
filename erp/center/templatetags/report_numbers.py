from django import template

register = template.Library()


@register.filter
def report_money(value):
    return f"{value:,}".replace(",", ".") + " đ"
