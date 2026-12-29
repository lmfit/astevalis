.. include:: _config.rst

Installation
==============

astevalis needs Python 3.12 or later and the following packages:

* `asteval`_ 1.0.9 or later
* `wxPython`_ 4.2.5 or later
* `wxutils`_, for themed widgets and Dark / Light Mode detection
* `pyshortcuts`_ to create Desktop shortcuts.
* `numpy`_

and, optionally, `wxmplot`_ for plotting::

    pip install astevalis

From a checkout of the source code, install astevalis itself with::

    pip install .

or, with plotting support::

    pip install ".[plot]"

This installs the command ``astevalis``.

Running
~~~~~~~~~

.. code-block:: sh

    astevalis                # shell only
    astevalis script.apy     # also open one or more files in the editor
    astevalis --version      # print version
    astevalis -m             # create desktop shortcut to launch astevalis

Dropping files onto the window, or double-clicking one when astevalis is the
registered application on macOS, opens them as well.

Acknowlegements and License
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~`

.. literalinclude:: ../LICENSE
