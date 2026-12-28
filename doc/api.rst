Astevalis Programming interface
========================================

The shell can be used without the window: :py:class:`astevalis.interpreter.Interpreter`
is a small REPL object that sends lines of text to an asteval interpreter.

.. code-block:: python

    from astevalis.interpreter import Interpreter

    shell = Interpreter(showInterpIntro=False)
    shell.push('x = 3')
    shell.push('x * 2')           # prints 6, and sets _
    shell.locals['_']             # 6

.. automodule:: astevalis.interpreter
   :members: Interpreter, make_asteval
   :member-order: bysource

.. automodule:: astevalis.theme
   :members: ThemeManager, style_stc, palette
