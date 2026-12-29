.. include:: _config.rst

Configuration
===============


Startup script
~~~~~~~~~~~~~~~~~~

If the file ``~/.astevalis`` exists it is run in the shell namespace when astevalis
starts.  Use it to define your own functions and constants, or to
import modules into the Asteval namespace::

    # ~/.astevalis
    c_light = 299792458.0
    def hms(seconds):
        'format seconds as h:mm:ss'
        return '%d:%02d:%02d' % (seconds//3600, (seconds//60) % 60, seconds % 60)

Python's usual ``$PYTHONSTARTUP`` and ``~/.python`` are *not* read.

Dark Mode and Light Mode
~~~~~~~~~~~~~~~~~~~~~~~~~~

astevalis follows the operating system's appearance, using `wxutils`_ to detect
a change.  When the system switches between Dark Mode and Light Mode, the
shell, the editors, the text panes and the notebook tabs are recolored, and
files opened later use the current colors.

.. figure:: _static/astevalis_editor_dark.png
   :alt: astevalis in Dark Mode
   :width: 100%

   The same window in Dark Mode.

The colors are defined in :py:mod:`astevalis.theme`.
