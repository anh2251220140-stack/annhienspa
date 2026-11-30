"""URL and static tags for the standalone renderer of public templates."""
from urllib.parse import quote

from django import template
from django.template.defaulttags import url as compile_url

from .pages import PAGES


register = template.Library()
URLS = {f"core:{page[:-5]}": f"/{page}" for page in PAGES}


class PublicURLNode(template.Node):
    def __init__(self, node):
        self.node = node

    def render(self, context):
        path = URLS[self.node.view_name.resolve(context)]
        if self.node.asvar:
            context[self.node.asvar] = path
            return ""
        return path


@register.tag
def url(parser, token):
    node = compile_url(parser, token)
    if node.args or node.kwargs:
        raise template.TemplateSyntaxError("The public renderer needs a parameter-free path.")
    return PublicURLNode(node)


@register.simple_tag
def static(path):
    return "/static/" + quote(path)
