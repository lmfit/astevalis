.. include:: _config.rst

Astevalis Shell
=====================

The lower part of the window is an interactive shell.  Type a statement and
press ``Enter``.  Statements that are not yet complete -- a line ending in
``:`` or an open bracket -- continue on the next line with the ``...``
prompt, and a blank line ends the block::

    >>> x = np.linspace(0, 1, 5)
    >>> x * 2
    array([0. , 0.5, 1. , 1.5, 2. ])
    >>> def area(r): return np.pi * r**2
    ...
    >>> area(3)
    28.274333882308138

Everything is run by asteval, so the usual asteval rules apply: see the
`asteval`_ documentation for what is and is not supported.  Errors are
printed as one short message, without a traceback.  The value of the last
expression is stored in ``_``.

The `help()` function will show keybindings for using the Shell, or
help on a particular object.


Keybindings
~~~~~~~~~~~~~~~~

The interactive shell supports several Key bindings or easy navigation:

=================  ==================================================================
Home               Go to the beginning of the command or line.
Shift+Home         Select to the beginning of the command or line.
Shift+End          Select to the end of the line.
End                Go to the end of the line.
Ctrl+C             Copy selected text, removing prompts.
Ctrl+Shift+C       Copy selected text, retaining prompts.
Alt+C              Copy to the clipboard, including prefixed prompts.
Ctrl+X             Cut selected text.
Ctrl+V             Paste from clipboard.
Ctrl+Shift+V       Paste and run multiple commands from clipboard.
Ctrl+Up Arrow      Retrieve Previous History item.
Alt+P              Retrieve Previous History item.
Ctrl+Down Arrow    Retrieve Next History item.
Alt+N              Retrieve Next History item.
Shift+Up Arrow     Insert Previous History item.
Shift+Down Arrow   Insert Next History item.
F8                 Command-completion of History item.
                   (Type a few characters of a previous command and press F8.)
Ctrl+Enter         Insert new line into multiline command.
Ctrl+]             Increase font size.
Ctrl+[             Decrease font size.
Ctrl+=             Default font size.
Ctrl-Space         Show Auto Completion.
Ctrl-Alt-Space     Show Help (aka CallTip) for an object.
Shift+Enter        Complete Text from History.
Ctrl+F             Search
F3                 Search next
Ctrl+H             "hide" lines containing selection / "unhide"
F12                on/off "free-edit" mode
=================  ==================================================================


Namespace
~~~~~~~~~~~

The shell starts with Python's builtin functions, plus:

``np``
    the :py:mod:`numpy` module.  The functions of numpy and
    :py:mod:`math` are *not* put in the top level of the namespace: write
    ``np.sin(x)``, not ``sin(x)``.
``wi``
    ``wxmplot.interactive``.
``plot``, ``imshow``
    shortcuts for ``wi.plot`` and ``wi.imshow``, when wxmplot is installed.
``help``
    prints the docstring of an object, or its ``repr`` if it has none::

        >>> def sq(x):
        ...     'square of x'
        ...     return x*x
        ...
        >>> help(sq)
        square of x
        >>> help(3)
        3

``Run > Reset Namespace`` removes everything you defined, and keeps these
symbols.

Tab completion and hints
~~~~~~~~~~~~~~~~~~~~~~~~~~

Press ``Tab`` to complete the name before the cursor.  The names come from
the interpreter's symbol table, so they include the variables and functions
you have defined, as well as Python keywords.  Attributes are completed
after a ``.``, and modules after ``import`` or ``from ... import``.  If there
is one match it is inserted; otherwise the longest common prefix is inserted
and a list of the candidates is shown, with an icon for functions, modules,
variables and keywords.  Nothing is completed inside strings or comments.

``Ctrl+I`` (*Show Hint*) describes the name at the cursor in the status bar
and the Help tab, and the status bar updates as you move around.

Function Help (aka Calltip)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~!~

When you type ``(`` or ``,`` after a function, its signature and docstring
are placed in the **Help** tab, and that tab is brought to the front.  No
pop-up window is opened over your code.  When the cursor is in a file you are
editing, the Help tab is updated but not selected, so the file stays in
view; press ``Ctrl+I`` to bring it forward.


Browsable Symbol Table
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The **Symbols** tab shows a tree with all the variables and modules in
the Asteval namespace.

.. figure:: _static/astevalis_symbols.png
   :alt: The Symbols tab showing a browsable Tree with the values in the symbol table
   :width: 100%

   The Symbil Table view

History
~~~~~~~~~

The **History** tab lists the commands of the session.  *File > Export
History...* (``Ctrl+Shift+E``) writes them, oldest first, to a text file that
can be read back with *Import & Run File*.
