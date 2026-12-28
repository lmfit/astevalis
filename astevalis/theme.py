"""Automatic Dark / Light mode for astevalis, driven by wxutils.

``wxutils`` polls the operating system's appearance and calls registered
callbacks when it changes.  :class:`ThemeManager` registers one such callback
and restyles every window of the IDE (editor and shell STC controls, text
panes, the notebook and frame) from a light or a dark palette.
"""
import wx
from wx import stc

import wxutils
from wxutils.colors import register_darkdetect

LIGHT = dict(
    bg='#FFFFFF', fg='#000000', margin_bg='#C0C0C0', margin_fg='#404040',
    caret_line='#F2F6FF', edge='#DDDDDD', sel_bg='#A5CDFF', sel_fg='#000000',
    comment='#007F00', string='#7F007F', keyword='#00007F',
    triple='#7F0000', tripledq_fg='#000033', tripledq_bg='#FFFFE8',
    classname='#0000FF', defname='#007F7F', blockcomment='#7F7F7F',
    brace_fg='#0000FF', brace_bad='#FF0000', brace_bg='#FFFF88',
    eol_bg='#E0C0E0', error_line='#FFC8C8',
    calltip_bg='#FDFDEA', calltip_fg='#000000',
    panel_bg='#F0F0E6',
    caret_ro='#FF0000',
)

DARK = dict(
    bg='#1E1E1E', fg='#E6E6E6', margin_bg='#2C2C2C', margin_fg='#8A8A8A',
    caret_line='#2A2D35', edge='#444444', sel_bg='#314F78', sel_fg='#FFFFFF',
    comment='#6A9955', string='#CE9178', keyword='#569CD6',
    triple='#D7BA7D', tripledq_fg='#CE9178', tripledq_bg='#262626',
    classname='#4EC9B0', defname='#DCDCAA', blockcomment='#8A8A8A',
    brace_fg='#FFD700', brace_bad='#FF6060', brace_bg='#3A3A3A',
    eol_bg='#5A3A5A', error_line='#5A2323',
    calltip_bg='#2D2D3A', calltip_fg='#E6E6E6',
    panel_bg='#14141E',
    caret_ro='#FF6060',
)


def palette(dark):
    return DARK if dark else LIGHT


def system_is_dark():
    """True when the operating system is currently in Dark Mode."""
    if wxutils is None:
        return False
    return bool(wxutils.is_dark_theme())


def style_stc(win, p):
    """Apply palette *p* to a StyledTextCtrl using the Python lexer styles."""
    win.StyleSetForeground(stc.STC_STYLE_DEFAULT, p['fg'])
    win.StyleSetBackground(stc.STC_STYLE_DEFAULT, p['bg'])
    win.StyleClearAll()             # propagate default colors to all styles

    win.StyleSetForeground(stc.STC_STYLE_LINENUMBER, p['margin_fg'])
    win.StyleSetBackground(stc.STC_STYLE_LINENUMBER, p['margin_bg'])
    win.StyleSetForeground(stc.STC_STYLE_BRACELIGHT, p['brace_fg'])
    win.StyleSetBackground(stc.STC_STYLE_BRACELIGHT, p['brace_bg'])
    win.StyleSetForeground(stc.STC_STYLE_BRACEBAD, p['brace_bad'])
    win.StyleSetBackground(stc.STC_STYLE_BRACEBAD, p['brace_bg'])
    win.StyleSetForeground(stc.STC_STYLE_INDENTGUIDE, p['edge'])

    fore = {
        stc.STC_P_COMMENTLINE: p['comment'],
        stc.STC_P_STRING: p['string'],
        stc.STC_P_CHARACTER: p['string'],
        stc.STC_P_WORD: p['keyword'],
        stc.STC_P_TRIPLE: p['triple'],
        stc.STC_P_TRIPLEDOUBLE: p['tripledq_fg'],
        stc.STC_P_CLASSNAME: p['classname'],
        stc.STC_P_DEFNAME: p['defname'],
        stc.STC_P_COMMENTBLOCK: p['blockcomment'],
        stc.STC_P_STRINGEOL: p['fg'],
    }
    for style, color in fore.items():
        win.StyleSetForeground(style, color)
    for style in (stc.STC_P_WORD, stc.STC_P_CLASSNAME, stc.STC_P_DEFNAME):
        win.StyleSetBold(style, True)
    win.StyleSetBackground(stc.STC_P_TRIPLEDOUBLE, p['tripledq_bg'])
    win.StyleSetBackground(stc.STC_P_STRINGEOL, p['eol_bg'])

    win.SetSelForeground(True, p['sel_fg'])
    win.SetSelBackground(True, p['sel_bg'])
    win.SetCaretForeground(p['fg'])
    win.SetCaretLineBackground(p['caret_line'])
    win.SetEdgeColour(p['edge'])
    win.CallTipSetBackground(p['calltip_bg'])
    win.CallTipSetForeground(p['calltip_fg'])
    # Bare margins (markers, folding) use the line number background.
    for m in range(5):
        if win.GetMarginType(m) == stc.STC_MARGIN_SYMBOL:
            win.SetMarginBackground(m, p['margin_bg'])
    win.SetFoldMarginColour(True, p['margin_bg'])
    win.SetFoldMarginHiColour(True, p['margin_bg'])
    win.Refresh()


def style_text(ctrl, bg, fg):
    ctrl.SetBackgroundColour(bg)
    ctrl.SetForegroundColour(fg)
    # Rich text controls keep their own default attribute.
    try:
        ctrl.SetDefaultStyle(wx.TextAttr(fg, bg))
    except Exception:
        pass
    wx.CallAfter(ctrl.Refresh)


class ThemeManager:
    """Keeps an IDEFrame's colors in step with the system appearance."""

    def __init__(self, frame):
        self.frame = frame
        self.dark = None
        if register_darkdetect is not None:
            register_darkdetect(self.onSystemChange)
        wx.CallAfter(self.apply)

    # called by wxutils (possibly with ``is_dark`` keyword) on a change
    def onSystemChange(self, is_dark=None):
        if not self.frame:      # frame already destroyed
            raise RuntimeError('frame deleted')
        if is_dark is None:
            is_dark = system_is_dark()
        wx.CallAfter(self.apply, bool(is_dark))

    def apply(self, dark=None):
        """Restyle the whole frame; *dark* defaults to the system setting."""
        frame = self.frame
        if not frame:
            return
        if dark is None:
            dark = system_is_dark()
        if dark == self.dark:
            return
        self.dark = dark
        p = palette(dark)

        frame.SetBackgroundColour(p['panel_bg'])
        for win in self._stcWindows():
            style_stc(win, p)
        frame.themeChanged(dark, p)
        frame.Refresh()

    def _stcWindows(self):
        frame = self.frame
        wins = [frame.shell, frame.crust.filling.text]
        wins.extend(frame.editors())
        return [w for w in wins if w]

    def colors(self):
        return palette(bool(self.dark))

    def styleNewEditor(self, editor):
        """Apply the current palette to a freshly created editor."""
        if self.dark is not None:
            style_stc(editor, palette(self.dark))
