from django import template

from pyverse.playground import hashcodec

register = template.Library()


@register.simple_tag
def playground_url(code, library="python"):
    """``/playground/<library>/#code=…``, or ``""`` if ``code`` cannot be shared."""
    frag = hashcodec.fragment(code or "")
    return f"/playground/{library}/#{frag}" if frag else ""
