# Sphinx configuration for the astevalis documentation.
import os
import sys
from datetime import date

sys.path.insert(0, os.path.abspath('..'))

extensions = ['sphinx.ext.autodoc',
              'sphinx.ext.napoleon',
              'sphinx.ext.intersphinx',
              'sphinx_copybutton',
              "sphinx_design",
              'sphinx_design']

intersphinx_mapping = {'py': ('https://docs.python.org/3/', None),
                       'asteval': ('https://lmfit.github.io/asteval/', None)}

templates_path = ['_templates']
source_suffix = {'.rst': 'restructuredtext'}
master_doc = 'index'
exclude_patterns = ['_build']

project = 'astevalis'
copyright = '{}, Matthew Newville, The University of Chicago'.format(date.today().year)

from astevalis.version import version  # noqa: E402
release = version

add_function_parentheses = True
add_module_names = True
pygments_style = 'sphinx'

html_logo = "_static/astevalis.png"
html_theme = 'breeze'
html_title = 'Astevalis: Editor and Shell for asteval'
html_short_title = 'Astevalis'
html_theme_options = {"external_links": ["https://github.com/lmfit/astevalis"]}
html_sidebars = {
  'index': ["indexsidebar.html",  "sourcelink.html", "searchbox.html"],
  "*": [ "localtoc.html",  "relations.html", "sourcelink.html", "searchbox.html"]
}

html_static_path = ['_static']
html_show_sourcelink = True
htmlhelp_basename = 'astevalisdoc'
