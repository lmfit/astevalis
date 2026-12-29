.. astevalis documentation master file

.. include:: _config.rst

:bdg-link-info:`GitHub <https://github.com/lmfit/astevalis>`
:bdg-link-info:`PyPI <https://pypi.org/project/astevalis/>`
Latest Release: |release|

========================================================
  Astevalis: Shell and Editor for asteval
========================================================

**astevalis** is an interactive shell (REPL) and small editor for `asteval`_,
the safe, minimal Python expression evaluator.  It is written with
`wxPython`_ and derived from wx.py / PyCrust.  Everything you type is
evaluated by an :py:class:`asteval.Interpreter`, so you work in an
asteval namespace, with the safety features and the limits of asteval, but
with the conveniences of an IDE:

* a Python-like shell with history, multi-line input and **tab completion**
  and **hints** built from the interpreter's symbol table;
* help and docstrings shown in a dedicated **Help** tab, never in
  pop-ups that cover your code;
* a **Symbols** browser, a **History** list and your open **files**, all
  as tabs of one notebook above the shell;
* a tabbed editor with syntax highlighting, line numbers, find / replace,
  and *Run Script*, *Run Selection*, and *Import & Run File*;
* ``numpy`` available as ``np`` and plotting from `wxmplot`_;
* follows the system **Dark Mode** and **Light Mode** automatically.

.. figure:: _static/astevalis_repl.png
   :alt: The main astevalis window, with the namespace browser above the shell
   :width: 100%

   The astevalis window: the notebook (Help, Symbols, History and open
   files) above the interactive shell.

.. toctree::
   :maxdepth: 2

   installation
   shell
   editor
   configuration
   api
