from django.conf import settings
from django.template import Library

register = Library()

# Plot filenames and the corresponding global statistics in plots/gendat.pl.
CHARTS = (
    ('population', 'Population', 'population'),
    ('cities', 'Cities', 'cities'),
    ('production', 'Production', 'production'),
    ('trade', 'Trade', 'trade'),
    ('units', 'Units', 'units'),
    ('kills', 'Units killed', 'units_killed'),
    ('pollution', 'Pollution', 'pollution'),
)


@register.inclusion_tag('games/charts.html')
def game_charts(game_name, statistics):
    latest = max(statistics, key=lambda row: row.turn)
    return {
        'base_url': '{}/plots/{}'.format(settings.MEDIA_URL.rstrip('/'), game_name),
        'game_name': game_name,
        'turn': latest.turn,
        'charts': [
            (filename, label, getattr(latest, field))
            for filename, label, field in CHARTS
        ],
    }
