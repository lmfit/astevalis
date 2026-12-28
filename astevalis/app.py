"""astevalish: am interactive REPL and Editor for asteval.

Scripts are run by the *same* asteval interpreter the shell uses, so
anything defined in a script is immediately available at the prompt (and in
the namespace browser), much like ``%run`` in IPython.

"""

import os
import sys
import asteval
from argparse import ArgumentParser
import wx
import wx.adv
from pathlib import Path
import wx.lib.agw.flatnotebook as fnb
import wxutils
from wxutils import (AppConfig, WxApplication, FileSave, FileOpen,
                     add_application_arguments, handle_shortcut_arguments)

from wx import stc

from .editor import editwindow
from .completion import CompletionMixin
from .crust import Crust
from .theme import ThemeManager
from .version import version
from .interpreter import make_asteval

APP_NAME = 'astevalis'
RUN_WILDCARD = ('Ast / Python text (*.py;*.apy*.txt)|*.py;*.apy;*.txt|'
                'All files (*.*)|*')
WILDCARD = ('Python/asteval scripts (*.py)|*.py|'
            'Text files (*.txt)|*.txt|All files (*.*)|*')

ID_RUN = wx.NewIdRef()
ID_RUN_SELECTION = wx.NewIdRef()
ID_IMPORT_RUN = wx.NewIdRef()
ID_EXPORT_HISTORY = wx.NewIdRef()
ID_RESET = wx.NewIdRef()
ID_CLEAR_SHELL = wx.NewIdRef()
ID_COMMENT = wx.NewIdRef()
ID_INDENT = wx.NewIdRef()
ID_DEDENT = wx.NewIdRef()
ID_GOTO = wx.NewIdRef()
ID_FIND = wx.NewIdRef()
ID_FIND_NEXT = wx.NewIdRef()
ID_FIND_PREV = wx.NewIdRef()
ID_REPLACE = wx.NewIdRef()
ID_ZOOM_IN = wx.NewIdRef()
ID_ZOOM_OUT = wx.NewIdRef()
ID_ZOOM_RESET = wx.NewIdRef()
ID_LINENUMS = wx.NewIdRef()
ID_WRAP = wx.NewIdRef()
ID_WHITESPACE = wx.NewIdRef()
ID_COMPLETE = wx.NewIdRef()
ID_HINT = wx.NewIdRef()
ID_AUTOPOPUP = wx.NewIdRef()
ID_HINTBAR = wx.NewIdRef()
ID_FOCUS_SHELL = wx.NewIdRef()
ID_FOCUS_EDITOR = wx.NewIdRef()

APP_CONFIG = AppConfig(
    name="Astevalis",
    assets=str(Path(__file__).resolve().parent / "icons"),
    description="Asteval Shell and Editor",
    application_id="astevalis.astevalis"
)


MARKER_ERROR = 1

def version_banner():
    pyvers, pybuild = [w.strip() for w in sys.version.split('|', 1)]
    banner = [f'Astevalis: Astevel Shell and Editor {version}',
              f'  asteval:  {asteval.__version__}',
              f'  Python:   {pyvers}  {sys.platform}',
              f'  Build:    {pybuild}',
              f'  wxPython: {wx.VERSION_STRING}',
              '  borrowing heavily from wxPython PyCrust, PyShell, PyFilling', '']
    return '\n'.join(banner)

class AstevalisEditor(CompletionMixin, editwindow.EditWindow):
    """editable file."""
    _untitled = 0
    def __init__(self, parent, frame, filepath=None):
        editwindow.EditWindow.__init__(self, parent)
        self.frame = frame
        self.filepath = None
        self.modified = False
        self.autoPopup = True       # pop up completions while typing
        self.autoPopupMinChars = 3
        self._implicitPopup = False

        self.setDisplayLineNumbers(True)
        self.SetMarginWidth(1, 48)
        self.SetCaretLineVisible(True)
        self.SetCaretLineBackground('#F2F6FF')
        self.SetIndentationGuides(stc.STC_IV_LOOKBOTH)
        self.SetTabIndents(True)
        self.SetBackSpaceUnIndents(True)
        self.SetIndent(4)
        self.SetEdgeMode(stc.STC_EDGE_LINE)
        self.SetEdgeColumn(79)
        self.SetEdgeColour('#DDDDDD')
        self.MarkerDefine(MARKER_ERROR, stc.STC_MARK_BACKGROUND,
                          background='#FFC8C8')

        self.Bind(wx.EVT_KEY_DOWN, self.OnKeyDown)
        self.Bind(stc.EVT_STC_CHARADDED, self.OnCharAdded)
        self.Bind(stc.EVT_STC_SAVEPOINTREACHED, self.OnSavePoint)
        self.Bind(stc.EVT_STC_SAVEPOINTLEFT, self.OnSavePoint)
        self.Bind(stc.EVT_STC_MODIFIED, self.OnModified)

        if filepath:
            self.load(filepath)
        else:
            AstevalisEditor._untitled += 1
            self.title = 'untitled-%d.py' % AstevalisEditor._untitled

    # -- file handling -------------------------------------------------
    @property
    def name(self):
        return os.path.basename(self.filepath) if self.filepath else self.title

    def load(self, filepath):
        with open(filepath, 'r', encoding='utf-8', errors='replace') as fh:
            text = fh.read()
        self.SetText(text)
        self.EmptyUndoBuffer()
        self.SetSavePoint()
        self.filepath = os.path.abspath(filepath)
        self.title = os.path.basename(filepath)
        self.modified = False

    def save(self, filepath=None):
        filepath = filepath or self.filepath
        if not filepath:
            return False
        with open(filepath, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(self.GetText())
        self.filepath = os.path.abspath(filepath)
        self.title = os.path.basename(filepath)
        self.SetSavePoint()
        self.modified = False
        self.frame.updateTabs()
        return True

    def OnSavePoint(self, event):
        self.modified = self.GetModify()
        self.frame.updateTabs()
        event.Skip()

    def OnModified(self, event):
        # any edit invalidates error highlighting
        if event.GetModificationType() & (stc.STC_MOD_INSERTTEXT |
                                          stc.STC_MOD_DELETETEXT):
            self.clearErrors()
        event.Skip()

    # -- errors --------------------------------------------------------
    def clearErrors(self):
        self.MarkerDeleteAll(MARKER_ERROR)

    def markError(self, lineno):
        if lineno and 1 <= lineno <= self.GetLineCount():
            self.MarkerAdd(lineno - 1, MARKER_ERROR)

    def gotoLine(self, lineno):
        line = max(0, min(lineno - 1, self.GetLineCount() - 1))
        self.GotoLine(line)
        self.EnsureVisible(line)
        self.ScrollToLine(max(0, line - 5))

    # -- typing aids ---------------------------------------------------
    def _lineprefix(self):
        pos = self.GetCurrentPos()
        start = self.PositionFromLine(self.GetCurrentLine())
        return self.GetTextRange(start, pos)

    def OnKeyDown(self, event):
        key = event.GetKeyCode()
        plain = not (event.ControlDown() or event.AltDown() or
                     event.ShiftDown() or event.MetaDown())
        if key == wx.WXK_TAB and plain and not self.GetSelectedText():
            if self.AutoCompActive():
                self.AutoCompComplete()
                return
            self._implicitPopup = False
            before = self._lineprefix()
            # Tab completes after an identifier char or '.'; otherwise indent
            if before and (before[-1].isalnum() or before[-1] in '_.'):
                if self.tabComplete(self._interp(), before):
                    return
                self.frame.say('No completions')
                return
        elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and plain \
                and self.AutoCompActive() and self._implicitPopup:
            self.AutoCompCancel()           # typed text wins over the popup
        event.Skip()

    def OnCharAdded(self, event):
        key = event.GetKey()
        ch = chr(key) if 0 < key < 0x110000 else ''
        if key in (10, 13):
            self._autoindent()
        elif ch == '.' and self.autoComplete:
            self._autocomplete()
        elif ch in '(,' and self.autoCallTip:
            self._calltip()
        elif (ch.isalnum() or ch == '_') and self.autoPopup \
                and not self.AutoCompActive():
            self._autopopup()
        event.Skip()

    def _autopopup(self):
        before = self._lineprefix()
        partial, _ = self._interp().complete(before)
        # only pop up for identifiers (not numbers) of enough length
        if len(partial) >= self.autoPopupMinChars and not partial[0].isdigit():
            self._implicitPopup = bool(self.showCompletions(self._interp(), before))

    def _autoindent(self):
        line = self.GetCurrentLine()
        if line == 0:
            return
        prev = self.GetLine(line - 1).rstrip()
        indent = self.GetLineIndentation(line - 1)
        if prev.endswith(':'):
            indent += self.GetIndent()
        if indent:
            self.SetLineIndentation(line, indent)
            self.GotoPos(self.GetLineIndentPosition(line))

    def _interp(self):
        return self.frame.interp

    def _autocomplete(self):
        """Attribute completion right after typing '.'."""
        self._implicitPopup = False
        self.showCompletions(self._interp(), self._lineprefix())

    def _calltip(self, explicit=False):
        """Send the calltip for the enclosing call to the Calltip tab."""
        try:
            _name, _argspec, tip = self._interp().callTipAt(self._lineprefix())
        except Exception:
            return False
        if tip:
            self.frame.showCalltip(tip, explicit)
        return bool(tip)

    def showHint(self):
        """Explicit hint: calltip of the enclosing call, else of the word."""
        if self._calltip(explicit=True):
            return
        word = self.expressionAtCaret()
        text = self.frame.interp.hint(word)
        if text:
            self.frame.showCalltip(text, True)

    def expressionAtCaret(self):
        """Dotted identifier surrounding the caret ('' if none)."""
        line = self.GetCurrentLine()
        text = self.GetLine(line)
        col = len(self.GetTextRange(self.PositionFromLine(line),
                                    self.GetCurrentPos()))
        a = col
        while a > 0 and (text[a - 1].isalnum() or text[a - 1] in '_.'):
            a -= 1
        b = col
        while b < len(text) and (text[b].isalnum() or text[b] == '_'):
            b += 1
        return text[a:b].strip('.')

    # -- editing commands ---------------------------------------------
    def _selected_lines(self):
        first = self.LineFromPosition(self.GetSelectionStart())
        end = self.GetSelectionEnd()
        last = self.LineFromPosition(end)
        if last > first and end == self.PositionFromLine(last):
            last -= 1
        return first, last

    def toggleComment(self):
        first, last = self._selected_lines()
        lines = [self.GetLine(i) for i in range(first, last + 1)]
        nonblank = [ln for ln in lines if ln.strip()]
        uncomment = bool(nonblank) and all(ln.lstrip().startswith('#')
                                           for ln in nonblank)
        self.BeginUndoAction()
        try:
            for i in range(first, last + 1):
                text = self.GetLine(i)
                if not text.strip():
                    continue
                ind = self.GetLineIndentPosition(i)
                if uncomment:
                    n = 2 if text.lstrip().startswith('# ') else 1
                    self.SetSelection(ind, ind + n)
                    self.ReplaceSelection('')
                else:
                    self.InsertText(ind, '# ')
        finally:
            self.EndUndoAction()
        self.SetSelection(self.PositionFromLine(first),
                          self.GetLineEndPosition(last))

    def shiftIndent(self, direction):
        first, last = self._selected_lines()
        width = self.GetIndent()
        self.BeginUndoAction()
        try:
            for i in range(first, last + 1):
                if self.GetLine(i).strip() or first == last:
                    new = max(0, self.GetLineIndentation(i) + direction * width)
                    self.SetLineIndentation(i, new)
        finally:
            self.EndUndoAction()

    def codeToRun(self):
        """Selected text, else the current line."""
        text = self.GetSelectedText()
        if not text:
            text = self.GetLine(self.GetCurrentLine())
        return text.rstrip('\r\n')

    # -- searching -----------------------------------------------------
    def find(self, text, flags=wx.FR_DOWN, wrap=True):
        sflags = 0
        if flags & wx.FR_MATCHCASE:
            sflags |= stc.STC_FIND_MATCHCASE
        if flags & wx.FR_WHOLEWORD:
            sflags |= stc.STC_FIND_WHOLEWORD
        down = bool(flags & wx.FR_DOWN)
        old = self.GetSelection()
        for attempt in range(2 if wrap else 1):
            if attempt:
                edge = 0 if down else self.GetTextLength()
                self.SetSelection(edge, edge)
            else:
                edge = self.GetSelectionEnd() if down else self.GetSelectionStart()
                self.SetSelection(edge, edge)
            self.SearchAnchor()
            pos = (self.SearchNext if down else self.SearchPrev)(sflags, text)
            if pos >= 0:
                self.EnsureCaretVisible()
                return True
        self.SetSelection(*old)
        return False


class AstevalisFrame(wx.Frame):
    """Main window."""

    def __init__(self, files=(), size=(1050, 825), aeval=None, with_inspect=False):
        wx.Frame.__init__(self, None, title='astevalis', size=size,
                          style=wx.DEFAULT_FRAME_STYLE)
        self.with_inspect = with_inspect
        self.findData = wx.FindReplaceData(wx.FR_DOWN)
        self.findDlg = None
        self.hintsOn = True
        self.lastdir = os.getcwd()

        self.CreateStatusBar(4)
        self.SetStatusWidths([-2, -3, 130, 70])
        self._lastHintKey = None

        # main splitter: one FlatNotebook (Namespace / Calltip / History plus
        # one tab per open file) above the shell.
        self.splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE|wx.SP_3D)
        self.splitter.SetMinimumPaneSize(200)
        self.crust = Crust(self.splitter, aeval=aeval, rootLabel='symbols')
        self.shell = self.crust.shell

        # Take the tool notebook out of the Crust, leaving it just the shell.
        # File views are added to this same notebook as extra tabs.
        crust = self.crust
        crust._shouldsplit = False          # don't re-split shell/tools later
        self.notebook = self.tools = crust.notebook
        self.notebook.Reparent(self.splitter)
        crust.calltip.nbTab = self._pageIndex(crust.calltip)
        # While typing in a file, calltips update the Calltip tab without
        # switching to it (so the file you are editing stays in view).
        crust.calltip.canSwitch = lambda: not isinstance(
            wx.Window.FindFocus(), AstevalisEditor)
        self._lastEditor = None

        self.splitter.SplitHorizontally(self.notebook, self.crust, -320)
        self.splitter.SetSashGravity(1.0)   # extra height goes to the top

        self._loadStartupSymbols()
        self.theme = ThemeManager(self)

        self._createMenus()
        self._createToolBar()
        self._bindEvents()
        self.SetDropTarget(_FileDrop(self))

        self._editorsShown = True
        self._bottomHeight = 300      # REPL height while editors are shown
        self._started = False
        for path in files:
            self.openFile(path)
        if not self.editors():
            # No file to edit: hide the editor pane so the REPL is front
            # and centre.  It reappears on File > New / Open.
            self.hideEditors()
        self.SetSize(size)
        if not self.editors():
            self.shell.SetFocus()
        wx.CallAfter(setattr, self, '_started', True)

    def _loadStartupSymbols(self):
        """Provide ``np`` (numpy), ``wi`` (wxmplot.interactive), ``plot`` and
        ``imshow`` in the namespace.

        Done after ~/.asteval has run, and never overrides a name it defined.
        numpy's functions are *not* put at the top level: use ``np.sin``."""
        symbols = {}
        problems = []
        try:
            import numpy
            symbols['np'] = numpy
        except ImportError as exc:
            problems.append('numpy (%s)' % exc)
        try:
            import wxmplot.interactive as wi
            symbols.update(wi=wi)
        except ImportError as exc:
            problems.append('wxmplot (%s)' % exc)
        self.startupSymbols = symbols
        self.plotError = None
        if problems:
            self.plotError = 'not available: ' + ', '.join(problems)
            self.SetStatusText(self.plotError, 0)
        for name, obj in symbols.items():
            self.interp.symtable[name] = obj # .setdefault(name, obj)

    # -- layout: REPL emphasised until there is a file to edit ----------
    def showEditors(self):
        if self._editorsShown:
            return
        self._editorsShown = True
        self.splitter.SetSashPosition(
            self.splitter.GetSize().height - self._bottomHeight)

    def hideEditors(self):
        if not self._editorsShown:
            return
        self._editorsShown = False
        if self._started:       # remember the user's layout (not startup's)
            self._bottomHeight = max(
                150, self.splitter.GetSize().height
                - self.splitter.GetSashPosition())
        self.splitter.SetSashPosition(170)   # small top strip, big REPL

    # -- helpers -------------------------------------------------------
    @property
    def interp(self):
        return self.shell.interp

    def _pages(self):
        return [self.notebook.GetPage(i)
                for i in range(self.notebook.GetPageCount())]

    def _pageIndex(self, win):
        return self._pages().index(win)

    def _selectedPage(self):
        idx = self.notebook.GetSelection()
        return self.notebook.GetPage(idx) if idx >= 0 else None

    def editors(self):
        """The open file views (editor tabs), in tab order."""
        return [p for p in self._pages() if isinstance(p, AstevalisEditor)]

    def currentEditor(self):
        """The editor on the selected tab, else the last one used."""
        page = self._selectedPage()
        if isinstance(page, AstevalisEditor):
            return page
        if self._lastEditor in self.editors():
            return self._lastEditor
        return None

    def updateTabs(self):
        if not self or not self.notebook:
            return
        for ed in self.editors():
            i = self._pageIndex(ed)
            label = ed.name + (' *' if ed.modified else '')
            if self.notebook.GetPageText(i) != label:
                self.notebook.SetPageText(i, label)
        ed = self.currentEditor()
        if ed:
            edmod = '*' if ed.modified else ''
            self.SetTitle(f'{ed.name}{edmod} - astevalis')
        else:
            self.SetTitle('astevalis')

    def updateStatus(self):
        ed = self.currentEditor()
        if not ed:
            return
        line = ed.GetCurrentLine() + 1
        col = ed.GetColumn(ed.GetCurrentPos()) + 1
        self.SetStatusText('%s' % (ed.filepath or ed.name), 0)
        self.SetStatusText('Ln %d, Col %d' % (line, col), 2)
        self.SetStatusText('asteval', 3)
        self.updateHint(ed)

    def updateHint(self, ed):
        """Show a one-line hint for the symbol at the caret."""
        if not self.hintsOn:
            return
        word = ed.expressionAtCaret()
        if not word:
            return              # keep whatever is shown (e.g. a call's tip)
        key = (id(ed), word, len(self.interp.symtable))
        if key != self._lastHintKey:
            self._lastHintKey = key
            self.SetStatusText(self.interp.hint(word), 1)

    def say(self, text):
        self.SetStatusText(text, 0)

    def showCalltip(self, text, force=False):
        """Display a calltip in the 'Calltip' tab (never a popup).

        The tab comes to the front when filled, except while a file tab is
        active (so typing is never interrupted) unless ``force`` is set, as
        for an explicit hint request.  The first line is also shown in the
        status bar."""
        self.crust.calltip.display(text, force=force)
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), '')
        self.SetStatusText(first, 1)

    def _toggleHints(self, event):
        self.hintsOn = event.IsChecked()
        self._lastHintKey = None
        if not self.hintsOn:
            self.SetStatusText('', 1)

    def _toggleAutoPopup(self, event):
        for ed in self.editors():
            ed.autoPopup = event.IsChecked()

    # -- menus ---------------------------------------------------------
    def _createMenus(self):
        mb = wx.MenuBar()

        def item(menu, id_, label, handler, help=''):
            menu.Append(id_, label, help)
            self.Bind(wx.EVT_MENU, handler, id=id_)

        m = wx.Menu()
        item(m, wx.ID_NEW, '&New\tCtrl+N', lambda e: self.newFile())
        item(m, wx.ID_OPEN, '&Open...\tCtrl+O', self.OnOpen)
        item(m, ID_IMPORT_RUN, '&Import && Run File...\tCtrl+Shift+R',
             self.OnImportRun,
             'Run a file of Ast / Python text in the shell namespace '
             'without opening it in the editor')
        item(m, ID_EXPORT_HISTORY, 'E&xport History...\tCtrl+Shift+E',
             self.OnExportHistory,
             'Save the commands typed in the shell to a text file')
        m.AppendSeparator()
        item(m, wx.ID_SAVE, '&Save\tCtrl+S', self.OnSave)
        item(m, wx.ID_SAVEAS, 'Save &As...\tCtrl+Shift+S', self.OnSaveAs)
        item(m, wx.ID_CLOSE, '&Close Tab\tCtrl+W', self.OnCloseTab)
        m.AppendSeparator()
        item(m, wx.ID_EXIT, 'E&xit\tCtrl+Q', self.OnClose)
        mb.Append(m, '&File')

        m = wx.Menu()
        item(m, wx.ID_UNDO, '&Undo\tCtrl+Z', lambda e: self._focus('Undo'))
        item(m, wx.ID_REDO, '&Redo\tCtrl+Shift+Z', lambda e: self._focus('Redo'))
        m.AppendSeparator()
        item(m, wx.ID_CUT, 'Cu&t\tCtrl+X', lambda e: self._focus('Cut'))
        item(m, wx.ID_COPY, '&Copy\tCtrl+C', lambda e: self._focus('Copy'))
        item(m, wx.ID_PASTE, '&Paste\tCtrl+V', lambda e: self._focus('Paste'))
        item(m, wx.ID_SELECTALL, 'Select &All\tCtrl+A',
             lambda e: self._focus('SelectAll'))
        m.AppendSeparator()
        item(m, ID_COMMENT, 'Toggle Co&mment\tCtrl+/', self.OnComment)
        item(m, ID_INDENT, 'Indent\tCtrl+]', lambda e: self._edit('shiftIndent', 1))
        item(m, ID_DEDENT, 'Dedent\tCtrl+[', lambda e: self._edit('shiftIndent', -1))
        m.AppendSeparator()
        item(m, ID_FIND, '&Find...\tCtrl+F', self.OnFind)
        item(m, ID_REPLACE, 'Find && Replace...\tCtrl+H', self.OnReplace)
        item(m, ID_FIND_NEXT, 'Find Next\tCtrl+G', lambda e: self.findNext(True))
        item(m, ID_FIND_PREV, 'Find Previous\tCtrl+Shift+G',
             lambda e: self.findNext(False))
        item(m, ID_GOTO, '&Go to Line...\tCtrl+L', self.OnGoto)
        m.AppendSeparator()
        item(m, ID_COMPLETE, 'Complete\tCtrl+Space', self.OnComplete,
             'Show completions from the asteval namespace (also Tab)')
        item(m, ID_HINT, 'Show &Hint\tCtrl+I', self.OnHint,
             'Signature / description of the call or symbol at the caret')
        mb.Append(m, '&Edit')

        m = wx.Menu()
        item(m, ID_RUN, '&Run Script\tCtrl+R', self.OnRun,
             'Run the whole file in the shell namespace (also F5)')
        item(m, ID_RUN_SELECTION, 'Run &Selection / Line\tCtrl+Return',
             self.OnRunSelection)
        m.AppendSeparator()
        item(m, ID_RESET, 'Reset &Namespace', self.OnReset,
             'Remove all user-defined symbols')
        item(m, ID_CLEAR_SHELL, '&Clear Shell', self.OnClearShell)
        m.AppendSeparator()
        item(m, ID_FOCUS_SHELL, 'Focus Shell\tCtrl+Shift+J',
             lambda e: self.shell.SetFocus())
        item(m, ID_FOCUS_EDITOR, 'Focus Editor\tCtrl+Shift+K',
             lambda e: self._focusEditor())
        mb.Append(m, '&Run')

        m = wx.Menu()
        item(m, ID_ZOOM_IN, 'Zoom &In\tCtrl+=', lambda e: self._zoom(1))
        item(m, ID_ZOOM_OUT, 'Zoom &Out\tCtrl+-', lambda e: self._zoom(-1))
        item(m, ID_ZOOM_RESET, '&Actual Size\tCtrl+0', lambda e: self._zoom(0))
        m.AppendSeparator()
        m.AppendCheckItem(ID_LINENUMS, 'Line &Numbers').Check(True)
        m.AppendSeparator()
        for id_, label, handler in (
                (ID_AUTOPOPUP, 'Auto-popup &Completions', self._toggleAutoPopup),
                (ID_HINTBAR, 'Symbol &Hints in Status Bar', self._toggleHints)):
            it = m.AppendCheckItem(id_, label)
            it.Check(True)
            self.Bind(wx.EVT_MENU, handler, id=id_)
        m.AppendSeparator()
        m.AppendCheckItem(ID_WRAP, '&Wrap Lines')
        m.AppendCheckItem(ID_WHITESPACE, 'Show &Whitespace')
        for i, h in ((ID_LINENUMS, self.OnToggleLineNumbers),
                     (ID_WRAP, self.OnToggleWrap),
                     (ID_WHITESPACE, self.OnToggleWhitespace)):
            self.Bind(wx.EVT_MENU, h, id=i)
        mb.Append(m, '&View')

        m = wx.Menu()
        item(m, wx.ID_ABOUT, '&About Astevalis', self.OnAbout)
        mb.Append(m, '&Help')
        self.SetMenuBar(mb)

        self.SetAcceleratorTable(wx.AcceleratorTable([
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_F5, ID_RUN),
        ]))

    def _createToolBar(self):
        tb = self.CreateToolBar(wx.TB_HORIZONTAL | wx.TB_TEXT | wx.TB_NODIVIDER)
        art = wx.ArtProvider.GetBitmap
        sz = (20, 20)

        def tool(id_, label, art_id, help):
            tb.AddTool(id_, label, art(art_id, wx.ART_TOOLBAR, sz), help)

        tool(wx.ID_NEW, 'New', wx.ART_NEW, 'New file')
        tool(wx.ID_OPEN, 'Open', wx.ART_FILE_OPEN, 'Open file')
        tool(wx.ID_SAVE, 'Save', wx.ART_FILE_SAVE, 'Save file')
        tb.AddSeparator()
        tool(ID_RUN, 'Run', wx.ART_GO_FORWARD, 'Run script (F5)')
        tool(ID_RUN_SELECTION, 'Run Sel', wx.ART_EXECUTABLE_FILE,
             'Run selection or current line')
        tool(ID_RESET, 'Reset', wx.ART_DELETE, 'Reset namespace')
        tb.Realize()

    def _bindEvents(self):
        self.Bind(wx.EVT_CLOSE, self.OnClose)
        self.Bind(wx.EVT_IDLE, lambda e: (self.updateStatus(), e.Skip()))
        self.Bind(fnb.EVT_FLATNOTEBOOK_PAGE_CLOSING, self.OnPageClose)
        self.Bind(fnb.EVT_FLATNOTEBOOK_PAGE_CHANGED, self.OnPageChanged)
        self.Bind(wx.EVT_FIND, self.OnFindEvent)
        self.Bind(wx.EVT_FIND_NEXT, self.OnFindEvent)
        self.Bind(wx.EVT_FIND_REPLACE, self.OnReplaceEvent)
        self.Bind(wx.EVT_FIND_REPLACE_ALL, self.OnReplaceAllEvent)
        self.Bind(wx.EVT_FIND_CLOSE, self.OnFindClose)
        self.Bind(wx.EVT_UPDATE_UI, self.OnUpdateUI)

    def OnUpdateUI(self, event):
        ed = self.currentEditor()
        i = event.GetId()
        if i == wx.ID_SAVE:
            event.Enable(bool(ed and (ed.modified or not ed.filepath)))
        elif i in (ID_RUN, ID_RUN_SELECTION, wx.ID_SAVEAS, wx.ID_CLOSE,
                   ID_COMMENT, ID_INDENT, ID_DEDENT, ID_GOTO, ID_FIND,
                   ID_REPLACE, ID_FIND_NEXT, ID_FIND_PREV, ID_COMPLETE, ID_HINT):
            event.Enable(ed is not None)
        else:
            event.Skip()

    # -- generic edit routing ------------------------------------------
    def _focus(self, method):
        win = wx.Window.FindFocus()
        fn = getattr(win, method, None)
        if fn:
            fn()

    def _edit(self, method, *args):
        ed = self.currentEditor()
        if ed:
            getattr(ed, method)(*args)

    def _focusEditor(self):
        ed = self.currentEditor()
        if ed:
            ed.SetFocus()

    def _zoom(self, step):
        win = wx.Window.FindFocus()
        targets = [win] if isinstance(win, stc.StyledTextCtrl) else self.editors()
        for t in targets:
            t.SetZoom(0 if step == 0 else t.GetZoom() + step)

    # -- file commands -------------------------------------------------
    def themeChanged(self, dark, p):
        """Called by the ThemeManager after the palette has changed."""
        for ed in self.editors():
            ed.MarkerSetBackground(MARKER_ERROR, p['error_line'])

    def newFile(self):
        return self._addEditor(AstevalisEditor(self.notebook, self))

    def openFile(self, path):
        path = os.path.abspath(path)
        for ed in self.editors():
            if ed.filepath == path:
                self.notebook.SetSelection(self._pageIndex(ed))
                return ed
        if not os.path.exists(path):
            ed = AstevalisEditor(self.notebook, self)
            ed.filepath = path          # new file with this name
            ed.title = os.path.basename(path)
            return self._addEditor(ed)
        try:
            ed = AstevalisEditor(self.notebook, self, path)
        except (OSError, UnicodeError) as exc:
            self.message('Could not open %s:\n%s' % (path, exc), 'Open')
            return None
        self.lastdir = os.path.dirname(path)
        # replace a pristine untitled tab
        eds = self.editors()
        if len(eds) == 1 and not eds[0].filepath and not eds[0].modified \
                and not eds[0].GetTextLength():
            old = eds[0]
            new = self._addEditor(ed)
            self.notebook.DeletePage(self._pageIndex(old))
            self.updateTabs()
            return new
        return self._addEditor(ed)

    def _addEditor(self, ed):
        self.showEditors()
        self.theme.styleNewEditor(ed)
        if self.theme.dark is not None:
            ed.MarkerSetBackground(MARKER_ERROR, self.theme.colors()['error_line'])
        self.notebook.AddPage(ed, ed.name, select=True)
        self._lastEditor = ed
        self.updateTabs()
        ed.SetFocus()
        return ed

    def message(self, text, title):
        """Show a themed message dialog."""
        with wx.MessageDialog(self, text, title,
                              wx.OK | wx.ICON_INFORMATION) as dlg:
            dlg.ShowModal()


    def chooseOpen(self, title, wildcard):
        """Ask for existing files; returns a list of paths (maybe empty)."""
        paths = FileOpen(self, title, default_dir=self.lastdir,
                         multiple=True, wildcard=wildcard)
        return paths or []

    def chooseSave(self, title, default_file, wildcard):
        """Ask for a file to write, confirming an overwrite; None if cancelled."""
        path = FileSave(self, title, default_file=default_file,
                        default_dir=self.lastdir, wildcard=wildcard)
        if path and os.path.exists(path):
            with wx.Message1Dialog(self,
                    f'{path} lready exists.  Replace?',  title,
                    wx.YES_NO|wx.CANCEL|wx.ICON_QUESTION) as dlg:
                if dlg.ShowModal() != wx.ID_YES:
                    return None
        return path

    def OnOpen(self, event):
        for path in self.chooseOpen('Open file', WILDCARD):
            self.openFile(path)

    def saveEditor(self, ed, saveas=False):
        path = None
        if saveas or not ed.filepath:
            path = self.chooseSave('Save file', ed.name, WILDCARD)
            if not path:
                return False
            self.lastdir = os.path.dirname(path)
        try:
            ed.save(path)
        except OSError as exc:
            self.message('Could not save:\n%s' % exc, 'Save')
            return False
        self.say('Saved %s' % ed.filepath)
        return True

    def OnSave(self, event):
        ed = self.currentEditor()
        if ed:
            self.saveEditor(ed)

    def OnSaveAs(self, event):
        ed = self.currentEditor()
        if ed:
            self.saveEditor(ed, saveas=True)

    def confirmClose(self, ed):
        """Return False if the user cancelled."""
        if not ed.modified:
            return True
        self.notebook.SetSelection(self._pageIndex(ed))
        dlg = wx.MessageDialog(self, 'Save changes to %s?' % ed.name,
                               'Unsaved changes',
                               wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
        dlg.SetYesNoCancelLabels('Save', "Don't Save", 'Cancel')
        res = dlg.ShowModal()
        dlg.Destroy()
        if res == wx.ID_CANCEL:
            return False
        if res == wx.ID_YES:
            return self.saveEditor(ed)
        return True

    def OnCloseTab(self, event):
        ed = self.currentEditor()
        if ed is None:
            return
        if self.confirmClose(ed):
            self.notebook.DeletePage(self._pageIndex(ed))
            self._afterClose()

    def OnPageClose(self, event):
        """Tab 'x' clicked.  Only file tabs can be closed."""
        page = self.notebook.GetPage(event.GetSelection())
        if not isinstance(page, AstevalisEditor):
            event.Veto()
            self.say('The %s tab cannot be closed' %
                     self.notebook.GetPageText(event.GetSelection()))
        elif not self.confirmClose(page):
            event.Veto()
        else:
            wx.CallAfter(self._afterClose)

    def OnPageChanged(self, event):
        page = self._selectedPage()
        if isinstance(page, AstevalisEditor):
            self._lastEditor = page
            wx.CallAfter(lambda: page and page.SetFocus())
        self.updateTabs()
        event.Skip()

    def _afterClose(self):
        if self and not self.editors():
            self.hideEditors()
            self.shell.SetFocus()
        self.updateTabs()

    def OnClose(self, event):
        wi = self.interp.aeval.symtable.get('wi', None)
        if wi is not None:
            for win in wi.PLOT_DISPLAYS.values():
                win.Destroy()
            for win in wi.IMG_DISPLAYS.values():
                win.Destroy()

        for ed in self.editors():
            if not self.confirmClose(ed) and event.CanVeto():
                event.Veto()
                return
        self.shell.destroy()
        self.Destroy()

    # -- running -------------------------------------------------------
    def _runInShell(self, text, label, filename=None, echo=False, editor=None):
        sh = self.shell
        if editor:
            editor.clearErrors()
        sh.write(os.linesep)
        sh.write('# %s' % label)
        sh.write(os.linesep)
        busy = wx.BusyCursor()
        sh.waiting = True
        sh.lastUpdate = None
        try:
            errors = self.interp.run_text(text, filename=filename, echo=echo)
        finally:
            sh.waiting = False
            del busy
        self.interp.more = False
        sh.more = False
        sh.prompt()
        if errors:
            lines = [e.lineno for e in errors if e.lineno]
            if editor:
                for ln in lines:
                    editor.markError(ln)
                if lines:
                    editor.gotoLine(lines[-1])
            self.say('Error: %s' % errors[-1].get_error()[1].strip().splitlines()[-1])
        else:
            self.say('%s: done' % label)
        return errors

    def OnRun(self, event):
        ed = self.currentEditor()
        if not ed:
            return
        if ed.filepath and ed.modified:
            ed.save()                      # save before running, like most IDEs
        text = ed.GetText()
        self._runInShell(text, 'run %s' % ed.name,
                         filename=ed.filepath or ed.name, editor=ed)

    def OnImportRun(self, event):
        """Pick one or more text files and run them in the shell namespace."""
        for path in self.chooseOpen('Import and run file', RUN_WILDCARD):
            self.importAndRun(path)

    def importAndRun(self, path):
        """Run the file ``path`` in the shell namespace.  Returns errors."""
        path = os.path.abspath(path)
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as fh:
                text = fh.read()
        except OSError as exc:
            self.message('Could not read %s:\n%s' % (path, exc), 'Import')
            return None
        self.lastdir = os.path.dirname(path)
        return self._runInShell(text, 'import %s' % os.path.basename(path),
                                filename=path)

    def history(self):
        """Shell command history, oldest first."""
        return list(reversed(self.shell.history))

    def exportHistory(self, path):
        """Write the shell history to ``path``, one command per line."""
        commands = self.history()
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('\n'.join(commands) + ('\n' if commands else ''))
        return len(commands)

    def OnExportHistory(self, event):
        if not self.shell.history:
            self.message('The shell history is empty.', 'Export History')
            return
        path = self.chooseSave('Export history', 'asteval_history.py',
                               'Text files (*.txt;*.py;*.apy)|*.txt;*.py;*.apy|'
                               'All files (*.*)|*')
        if not path:
            return
        try:
            n = self.exportHistory(path)
        except OSError as exc:
            self.message('Could not write %s:\n%s' % (path, exc), 'Export History')
            return
        self.lastdir = os.path.dirname(path)
        self.say('Exported %d command(s) to %s' % (n, path))

    def OnRunSelection(self, event):
        ed = self.currentEditor()
        if not ed:
            return
        text = ed.codeToRun()
        if not text.strip():
            return
        self._runInShell(text, 'run selection', echo=True)

    def OnReset(self, event):
        keep = {k: self.interp.symtable[k]
                for k in ('shell', 'notebook', 'filling', 'help')
                if k in self.interp.symtable}
        aeval = self.interp.aeval
        for name in list(aeval.user_defined_symbols()):
            self.interp.symtable.pop(name, None)
        self.interp.symtable.update(keep)
        self.shell.write(os.linesep + '# namespace reset')
        self.shell.write(os.linesep)
        self.shell.prompt()
        try:
            self.crust.filling.tree.display()
        except Exception:
            pass
        self.say('Namespace reset')

    def OnClearShell(self, event):
        self.shell.clear()
        self.shell.prompt()

    # -- edit menu handlers --------------------------------------------
    def OnComplete(self, event):
        ed = self.currentEditor()
        if ed:
            ed._implicitPopup = False
            if not ed.showCompletions(self.interp, ed._lineprefix()):
                self.say('No completions')

    def OnHint(self, event):
        ed = self.currentEditor()
        if ed:
            ed.showHint()

    def OnComment(self, event):
        self._edit('toggleComment')

    def OnGoto(self, event):
        ed = self.currentEditor()
        if not ed:
            return
        n = wx.GetNumberFromUser('Line number:', '', 'Go to line',
                                 ed.GetCurrentLine() + 1, 1,
                                 ed.GetLineCount(), self)
        if n > 0:
            ed.gotoLine(n)

    def _showFindDialog(self, replace):
        if self.findDlg:
            self.findDlg.Destroy()
        ed = self.currentEditor()
        if ed and ed.GetSelectedText() and '\n' not in ed.GetSelectedText():
            self.findData.SetFindString(ed.GetSelectedText())
        style = wx.FR_REPLACEDIALOG if replace else 0
        self.findDlg = wx.FindReplaceDialog(
            self, self.findData, 'Find & Replace' if replace else 'Find', style)
        self.findDlg.Show()

    def OnFind(self, event):
        self._showFindDialog(False)

    def OnReplace(self, event):
        self._showFindDialog(True)

    def findNext(self, forward):
        ed = self.currentEditor()
        text = self.findData.GetFindString()
        if not ed:
            return
        if not text:
            self._showFindDialog(False)
            return
        flags = self.findData.GetFlags() & ~wx.FR_DOWN
        if forward:
            flags |= wx.FR_DOWN
        if not ed.find(text, flags):
            self.say('"%s" not found' % text)

    def OnFindEvent(self, event):
        ed = self.currentEditor()
        if ed and not ed.find(event.GetFindString(), event.GetFlags()):
            self.say('"%s" not found' % event.GetFindString())

    def _matches(self, ed, text, flags):
        sel = ed.GetSelectedText()
        if flags & wx.FR_MATCHCASE:
            return sel == text
        return sel.lower() == text.lower()

    def OnReplaceEvent(self, event):
        ed = self.currentEditor()
        if not ed:
            return
        text, flags = event.GetFindString(), event.GetFlags() | wx.FR_DOWN
        if self._matches(ed, text, flags):
            ed.ReplaceSelection(event.GetReplaceString())
        if not ed.find(text, flags):
            self.say('"%s" not found' % text)

    def OnReplaceAllEvent(self, event):
        ed = self.currentEditor()
        if not ed:
            return
        text, repl = event.GetFindString(), event.GetReplaceString()
        flags = event.GetFlags() | wx.FR_DOWN
        count = 0
        ed.BeginUndoAction()
        try:
            ed.SetSelection(0, 0)
            while ed.find(text, flags, wrap=False):
                ed.ReplaceSelection(repl)
                count += 1
        finally:
            ed.EndUndoAction()
        self.say('Replaced %d occurrence(s)' % count)

    def OnFindClose(self, event):
        if self.findDlg:
            self.findDlg.Destroy()
            self.findDlg = None

    # -- view menu -----------------------------------------------------
    def OnToggleLineNumbers(self, event):
        for ed in self.editors():
            ed.SetMarginWidth(1, 48 if event.IsChecked() else 0)

    def OnToggleWrap(self, event):
        mode = stc.STC_WRAP_WORD if event.IsChecked() else stc.STC_WRAP_NONE
        for ed in self.editors():
            ed.SetWrapMode(mode)

    def OnToggleWhitespace(self, event):
        for ed in self.editors():
            ed.SetViewWhiteSpace(stc.STC_WS_VISIBLEALWAYS if event.IsChecked()
                                 else stc.STC_WS_INVISIBLE)

    def OnAbout(self, event):
        info = wx.adv.AboutDialogInfo()
        info.SetName('astevalis')
        info.SetVersion(version)
        info.SetDescription(version_banner())
        wx.adv.AboutBox(info, self)


class _FileDrop(wx.FileDropTarget):
    def __init__(self, frame):
        wx.FileDropTarget.__init__(self)
        self.frame = frame

    def OnDropFiles(self, x, y, filenames):
        for f in filenames:
            self.frame.openFile(f)
        return True


def make_parser():
    parser = ArgumentParser(description="Astevalis: Asteval Shell and Editor")
    parser.add_argument('files', nargs='*', help='files to open in the editor')
    add_application_arguments(parser)
    return parser

def main(argv=None):
    """Entry point for the ``astevalis`` command."""
    parser = make_parser()
    args = parser.parse_args()

    if handle_shortcut_arguments(parser, args, APP_CONFIG, desktop=True):
        return
    if handle_shortcut_arguments(parser, args, APP_CONFIG, desktop=True):
        return

    app = WxApplication(APP_CONFIG)
    frame = AstevalisFrame(args.files, with_inspect=args.inspect)

    app.run(frame)
