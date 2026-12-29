"""Interpreter executes asteval commands on behalf of the Shell and IDE.

This keeps the interface that the PyCrust-derived Shell, Crust and editor
code expect (``push``, ``symtable``, ``more``, ``getAutoCompleteList`` ...) but
all code is run by an ``asteval.Interpreter`` rather than ``exec``.  The
symbol table of that interpreter *is* ``self.locals``, so the namespace
browser, autocompletion and calltips all see what the user's code sees.
"""

import ast
import codeop
import inspect
import keyword
import os
import re
import sys
import math
import numpy as np
import asteval
from asteval.astutils import Procedure

from . import dispatcher, introspect

def make_asteval(writer=None, err_writer=None):
    """Create an asteval Interpreter with imports enabled.

    By default none of numpy's or math's functions are put at the top level
    of the namespace: write ``np.sin``, not ``sin``.  ``np`` (numpy) is
    provided instead.  Pass ``use_numpy=True`` for asteval's usual flat
    namespace."""

    # imports are on by default, but not for an explicitly ``minimal`` one
    config = {'import': True, 'importfrom': True}
    aeval = asteval.Interpreter(writer=writer, err_writer=err_writer,
                                nested_symtable=False,
                                config=config, use_numpy=False)
    for name in list(aeval.symtable.keys()):
        if hasattr(math, name):
            del aeval.symtable[name]
    aeval.symtable['getattr'] = getattr
    aeval.symtable['setattr'] = setattr
    aeval.symtable['hasattr'] = hasattr
    aeval.symtable['np'] = np
    aeval.symtable['math'] = math
    aeval.symtable['help'] = help
    return aeval

def help(obj=None):
    """help for object"""
    dispatcher.send(signal='Shell.Help', sender=None, command=obj)

class Interpreter:
    """Interactive interpreter backed by asteval."""

    def __init__(self, aeval=None, rawin=None,
                 stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr,
                 **kws):
        self.stdin = stdin
        self.stdout = stdout
        self.stderr = stderr
        self.aeval = aeval
        if aeval is None:
            self.aeval = make_asteval(writer=stdout, err_writer=stderr)
        else:
            aeval.writer = stdout
            aeval.err_writer = stderr

        # The asteval symbol table is the user namespace.
        self.symtable = self.aeval.symtable
        if rawin:
            self.symtable['input'] = rawin

        if not hasattr(sys, 'ps1'):
            sys.ps1 = '>>> '
        if not hasattr(sys, 'ps2'):
            sys.ps2 = '... '
        self.more = False
        # List of lists to support recursive push().
        self.commandBuffer = []
        self.startupScript = None
        self.last_errors = []

    # ------------------------------------------------------------------
    # running code
    # ------------------------------------------------------------------
    def push(self, command):
        """Send one line of a command to the interpreter.

        Lines are accumulated until they form a complete statement.
        Returns True if more input is needed."""
        if not self.more:
            try:
                del self.commandBuffer[-1]
            except IndexError:
                pass
            self.commandBuffer.append([])
        self.commandBuffer[-1].append(command)
        source = '\n'.join(self.commandBuffer[-1])
        more = self.more = self.runsource(source)
        dispatcher.send(signal='Interpreter.push', sender=self,
                        command=command, more=more, source=source)
        return more

    def runsource(self, source):
        """Run source; return True if it is incomplete."""
        try:
            if codeop.compile_command(source, '<input>', 'single') is None:
                return True
        except (OverflowError, SyntaxError, ValueError):
            pass            # let asteval report the error
        self._run(source, echo=True)
        return False

    def _run(self, source, echo=False, show_errors=True):
        """Evaluate source with asteval, returning (result, errors)."""
        saved = sys.stdin, sys.stdout, sys.stderr
        sys.stdin, sys.stdout, sys.stderr = self.stdin, self.stdout, self.stderr
        # asteval can keep 'return' / error state from a previous run (e.g. a
        # script that failed after calling a function), which makes it silently
        # skip every later statement.  Start each run from a clean slate.
        self.aeval.error = []
        self.aeval.retval = None
        self.aeval._interrupt = None
        self.aeval._calldepth = 0
        result = None
        try:
            result = self.aeval.eval(source, show_errors=False)
        except KeyboardInterrupt:
            self.stderr.write('KeyboardInterrupt\n')
        except SystemExit:
            raise
        except Exception:
            import traceback
            self.stderr.write(traceback.format_exc())
        finally:
            errors = list(self.aeval.error)
            if show_errors:
                for err in errors:
                    self.stderr.write(err.get_error()[1].rstrip() + '\n')
            if echo and not errors and result is not None:
                self.symtable['_'] = result
                self.stdout.write(repr(result) + '\n')
            if sys.stdin is self.stdin:
                sys.stdin = saved[0]
            else:
                self.stdin = sys.stdin
            if sys.stdout is self.stdout:
                sys.stdout = saved[1]
            else:
                self.stdout = sys.stdout
            if sys.stderr is self.stderr:
                sys.stderr = saved[2]
            else:
                self.stderr = sys.stderr
        self.last_errors = errors
        return result, errors

    def run_text(self, text, filename=None, echo=False):
        """Run a whole script (e.g. an editor buffer).

        Returns a list of asteval errors (empty on success).  Each error has
        ``lineno`` and ``get_error()``.  With ``echo`` the value of the last
        expression is printed, as at the interactive prompt."""
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        if filename:
            self.symtable['__file__'] = filename
        _, errors = self._run(text, echo=echo)
        return errors

    def run_file(self, filename):
        """Run a script file."""
        with open(filename, 'r') as fh:
            return self.run_text(fh.read(), filename=filename)

    # ------------------------------------------------------------------
    # introspection
    # ------------------------------------------------------------------
    def getAutoCompleteKeys(self):
        """Return list of auto-completion keycodes."""
        return [ord('.')]

    def getAutoCompleteList(self, command='', *args, **kwds):
        """Return list of auto-completion options for a command."""
        return introspect.getAutoCompleteList(command, self.symtable,
                                              *args, **kwds)

    def getCallTip(self, command='', *args, **kwds):
        """Return call tip text for a command."""
        root = introspect.getRoot(command, terminator='(')
        obj = self.symtable.get(root) if root.isidentifier() else None
        if isinstance(obj, Procedure):
            return _procedure_calltip(obj)
        return introspect.getCallTip(command, self.symtable, *args, **kwds)

    # ------------------------------------------------------------------
    # symtable-based completion and hints
    # ------------------------------------------------------------------
    def complete(self, text):
        """Completions for the end of ``text`` (one line of code).

        Returns ``(partial, items)``: ``partial`` is the identifier fragment
        being completed and ``items`` a sorted list of ``(name, kind)``
        where kind is one of the ``KIND_*`` constants (or None).

        Names come from the asteval symbol table (user variables, functions
        and the builtins asteval provides) plus Python keywords; after a dot
        the attributes of the object the expression evaluates to; after
        ``import`` / ``from x import`` the available modules / names."""
        m = _WORD.search(text)
        partial = m.group(0) if m else ''
        before = text[:len(text) - len(partial)]
        if _in_string_or_comment(before):
            return partial, []

        names = None
        mod = _FROM_IMPORT.match(before)
        if mod:
            module = sys.modules.get(mod.group(1))
            if module is not None:
                names = [(n, None) for n in dir(module)]
        elif _IMPORT.match(before):
            names = [(n, KIND_MODULE) for n in _module_names()]
        elif before.endswith('.'):
            try:
                attrs = introspect.getAutoCompleteList(before, self.symtable)
            except Exception:
                attrs = []
            names = [(n, None) for n in attrs]
        else:
            names = [(n, _kind(v)) for n, v in list(self.symtable.items())]
            names += [(k, KIND_KEYWORD) for k in keyword.kwlist
                      if k not in self.symtable]

        low = partial.lower()
        show_private = partial.startswith('_')
        seen, items = set(), []
        for name, kind in names:
            if name in seen or not name.lower().startswith(low):
                continue
            if name.startswith('_') and not show_private:
                continue
            seen.add(name)
            items.append((name, kind))
        items.sort(key=lambda it: (it[0].lower(), it[0]))
        return partial, items

    def hint(self, expr):
        """One-line description of the object ``expr`` names, or ''.

        ``expr`` is an identifier or dotted name.  It is looked up in the
        symbol table and attributes are fetched without running properties,
        so this is safe to call on every cursor movement."""
        expr = expr.strip()
        if not _DOTTED.match(expr):
            return ''
        first, *rest = expr.split('.')
        if first in self.symtable:
            obj = self.symtable[first]
        elif first in keyword.kwlist:
            return '%s: Python keyword' % first
        else:
            return ''
        try:
            for attr in rest:
                obj = inspect.getattr_static(obj, attr)
                if isinstance(obj, (staticmethod, classmethod)):
                    obj = obj.__func__
        except AttributeError:
            return ''
        return describe(expr, obj)

    def callTipAt(self, text):
        """Calltip for the innermost unclosed call at the end of ``text``."""
        idx = enclosing_call(text)
        if idx is None:
            return ('', '', '')
        return self.getCallTip(text[:idx + 1])


KIND_FUNCTION, KIND_CLASS, KIND_MODULE, KIND_VARIABLE, KIND_KEYWORD = range(1, 6)

_WORD = re.compile(r'[^\W\d]\w*$|(?<=\W)\d\w*$')
_DOTTED = re.compile(r'^[^\W\d]\w*(\.[^\W\d]\w*)*$')
_FROM_IMPORT = re.compile(r'^\s*from\s+([\w.]+)\s+import\s+(?:[\w\s,]*,\s*)?$')
_IMPORT = re.compile(r'^\s*(?:import|from)\s+(?:[\w.]+\s*(?:as\s+\w+\s*)?,\s*)*$')
_MODULES = []


def _module_names():
    """Top-level importable module names (cached)."""
    if not _MODULES:
        import pkgutil
        names = set(sys.builtin_module_names)
        names.update(m.name for m in pkgutil.iter_modules())
        _MODULES.extend(sorted(n for n in names if not n.startswith('_')))
    return _MODULES


def _kind(obj):
    if isinstance(obj, Procedure) or inspect.isroutine(obj):
        return KIND_FUNCTION
    if inspect.isclass(obj):
        return KIND_CLASS
    if inspect.ismodule(obj):
        return KIND_MODULE
    return KIND_VARIABLE


def _in_string_or_comment(text):
    """True if the end of ``text`` is inside a string literal or comment."""
    quote = None
    i = 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == '\\':
                i += 1
            elif text.startswith(quote, i):
                i += len(quote) - 1
                quote = None
        elif c == '#':
            return True
        elif c in '\'"':
            quote = c * 3 if text.startswith(c * 3, i) else c
            i += len(quote) - 1
        i += 1
    return quote is not None


def enclosing_call(text):
    """Index of the '(' of the innermost unclosed call in ``text``, or None."""
    depth = 0
    for i in range(len(text) - 1, -1, -1):
        c = text[i]
        if c in ')]}':
            depth += 1
        elif c in '([{':
            if depth == 0:
                return i if c == '(' else None
            depth -= 1
    return None


def help_text(obj):
    """Docstring of *obj*, or ``repr(obj)`` when it has none.

    Works for functions defined in asteval code, modules, classes and any
    callable.  A plain value such as ``3`` or a list has no docstring of its
    own (only its type does), so it gets its ``repr``."""
    doc = None
    if hasattr(obj, '__body__') and hasattr(obj, '__argnames__'):
        doc = obj.__doc__                       # asteval Procedure
        if isinstance(doc, ast.Constant):
            doc = doc.value
        if not isinstance(doc, str):
            body = obj.__body__
            if body and isinstance(body[0], ast.Expr) and \
                    isinstance(body[0].value, ast.Constant):
                doc = body[0].value.value
        if isinstance(doc, str):
            doc = inspect.cleandoc(doc)
    elif inspect.ismodule(obj) or inspect.isclass(obj) or callable(obj) \
            or isinstance(obj, property):
        doc = inspect.getdoc(obj)
    elif '__doc__' in getattr(obj, '__dict__', {}) \
            or type(obj).__module__ != 'builtins' and \
            type(obj).__module__.split('.')[0] != 'numpy':
        doc = inspect.getdoc(obj)               # instance of a user class
    if isinstance(doc, str) and doc.strip():
        return doc
    return repr(obj)


def make_help(aeval):
    """Create the ``help`` function for an asteval namespace."""
    def help(obj=_NOARG):
        """help(obj): print the docstring of obj, or its repr if it has none."""
        if obj is _NOARG:
            text = help.__doc__
        else:
            text = help_text(obj)
        aeval.writer.write(text.rstrip() + '\n')
    return help


_NOARG = object()


def _first_doc_line(doc):
    if isinstance(doc, ast.Constant):
        doc = doc.value
    if isinstance(doc, str):
        for line in doc.strip().splitlines():
            if line.strip():
                return line.strip()
    return ''


def describe(name, obj):
    """One-line description of ``obj`` for hints."""
    if isinstance(obj, Procedure):
        _, argspec, _tip = _procedure_calltip(obj)
        doc = _first_doc_line(obj.__doc__) or _doc_from_body(obj)
        text = 'def %s(%s)' % (obj.name, argspec)
        return text + ('  --  ' + doc if doc else '')
    if inspect.ismodule(obj):
        doc = _first_doc_line(obj.__doc__)
        return 'module %s' % obj.__name__ + ('  --  ' + doc if doc else '')
    if inspect.isclass(obj) or callable(obj):
        label = 'class' if inspect.isclass(obj) else 'function'
        try:
            sig = str(inspect.signature(obj))
        except (TypeError, ValueError):
            sig = '(...)'
        doc = _first_doc_line(inspect.getdoc(obj))
        return '%s %s%s' % (label, name.split('.')[-1], sig) + \
            ('  --  ' + doc if doc else '')
    try:
        rep = repr(obj)
    except Exception:
        rep = '<unprintable>'
    rep = rep.replace('\n', ' ')
    if len(rep) > 70:
        rep = rep[:67] + '...'
    return '%s: %s = %s' % (name, type(obj).__name__, rep)


def _doc_from_body(proc):
    body = proc.__body__
    if body and isinstance(body[0], ast.Expr) and \
            isinstance(body[0].value, ast.Constant):
        return _first_doc_line(body[0].value.value)
    return ''


def _procedure_calltip(proc):
    """Call tip for a function defined in asteval code."""
    parts = [str(a) for a in (proc.__argnames__ or [])]
    for item in (proc.__kwargs__ or []):
        key, val = item if isinstance(item, (tuple, list)) else (item, '...')
        parts.append('%s=%s' % (key, val if isinstance(val, str) else repr(val)))
    if proc.__vararg__:
        parts.append('*%s' % proc.__vararg__)
    if proc.__varkws__:
        parts.append('**%s' % proc.__varkws__)
    argspec = ', '.join(parts)
    tip = '%s(%s)' % (proc.name, argspec)
    doc = proc.__doc__
    if isinstance(doc, ast.Constant):
        doc = doc.value
    if isinstance(doc, str) and doc.strip():
        tip += '\n\n' + doc.strip()
    return (proc.name, argspec, tip)
