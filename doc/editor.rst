The Editor
============

*File > New* (``Ctrl+N``) and *File > Open...* (``Ctrl+O``) open a file as a
new tab, next to the Help, Symbols, and History tabs.  The tab is named
for the file and gets a ``*`` while it has unsaved changes.  At startup no
file is open, so the shell has most of the window.

.. figure:: _static/astevalis_editor.png
   :alt: A script open in the editor tab, and its output in the shell
   :width: 100%

   A script in the editor, after *Run Script*.  The output appears in the
   shell.

The editor has line numbers, Python syntax highlighting, automatic
indentation after a ``:``, brace matching and a marker at column 79.
The same tab completion, hints and function help as the shell work in
the editor, and a completion list appears automatically after three
typed letters (switch this off in the *View* menu).

Running code
~~~~~~~~~~~~~~

====================================  ====================================
``Ctrl+R``, ``F5``                    **Run Script**: save the file and run
                                      it in the shell's namespace.
``Ctrl+Return``                       **Run Selection / Line**: run the
                                      selected text, or the current line.
``Ctrl+Shift+R``                      **Import & Run File...**: run any
                                      ``.py``, ``.ast`` or ``.txt`` file
                                      without opening it.
====================================  ====================================

Code runs in the same namespace as the shell, so a function defined in a
script can be called at the prompt afterwards.  If a script fails, the
offending line is highlighted in the editor and the message appears in the
shell.

Other shortcuts
~~~~~~~~~~~~~~~~~

====================================  ====================================
``Ctrl+S``, ``Ctrl+Shift+S``          Save, Save As
``Ctrl+W``                            Close the current file tab
``Ctrl+/``                            Toggle comment
``Ctrl+]``, ``Ctrl+[``                Indent, dedent
``Ctrl+F``, ``Ctrl+H``                Find, Find and Replace
``Ctrl+G``, ``Ctrl+Shift+G``          Find next, previous
``Ctrl+L``                            Go to line
``Ctrl+Space``                        Complete
``Ctrl+Shift+J``, ``Ctrl+Shift+K``    Focus the shell, the editor
``Ctrl+=``, ``Ctrl+-``, ``Ctrl+0``    Zoom in, out, actual size
====================================  ====================================

(On macOS, ``Ctrl`` is the ``Cmd`` key.)
