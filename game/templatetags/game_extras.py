from django.template import Library
from django.conf import settings
register = Library()

def graph(value, arg):
	return '<fieldset class="chart"><legend>%s</legend><img loading="lazy" alt="" src="%s/plots/%s/%s.svg"></fieldset>' % (value, settings.MEDIA_URL, arg, value)

register.filter('graph', graph)
