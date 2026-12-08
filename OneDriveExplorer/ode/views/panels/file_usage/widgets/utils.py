"""Small File Usage formatting helpers."""

import textwrap

def wrap(string, lenght=56):
    return '\n'.join(textwrap.wrap(string, lenght))
