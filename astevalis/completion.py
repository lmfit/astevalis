"""Tab completion for StyledTextCtrl windows, driven by asteval's symtable.

``CompletionMixin`` is mixed into the editor and the shell.  Both supply an
``interp`` (an :class:`astish.interpreter.Interpreter`) and the text of the
current line before the caret; the interpreter answers from its symbol table.
"""

import os

import wx

from .interpreter import (
    KIND_CLASS,
    KIND_FUNCTION,
    KIND_KEYWORD,
    KIND_MODULE,
    KIND_VARIABLE,
)

_COLORS = {
    KIND_FUNCTION: ('#7F3FBF', 'circle'),
    KIND_CLASS: ('#D08000', 'square'),
    KIND_MODULE: ('#2060C0', 'diamond'),
    KIND_VARIABLE: ('#208040', 'circle'),
    KIND_KEYWORD: ('#00007F', 'square'),
}


def _icon(color, shape, size=12):
    bmp = wx.Bitmap(size, size)
    dc = wx.MemoryDC(bmp)
    dc.SetBackground(wx.Brush(wx.WHITE))
    dc.Clear()
    dc.SetPen(wx.Pen(color))
    dc.SetBrush(wx.Brush(color))
    if shape == 'circle':
        dc.DrawCircle(size // 2, size // 2, size // 2 - 2)
    elif shape == 'square':
        dc.DrawRectangle(2, 2, size - 4, size - 4)
    else:
        mid = size // 2
        dc.DrawPolygon([(mid, 1), (size - 2, mid), (mid, size - 2), (2, mid)])
    dc.SelectObject(wx.NullBitmap)
    return bmp


class CompletionMixin:
    """Adds ``tabComplete`` / ``showCompletions`` to a StyledTextCtrl."""

    _completionImages = False

    def _registerCompletionImages(self):
        if self._completionImages:
            return
        for kind, (color, shape) in _COLORS.items():
            self.RegisterImage(kind, _icon(wx.Colour(color), shape))
        self._completionImages = True

    def showCompletions(self, interp, linetext):
        """Show the completion popup.  Returns the number of candidates."""
        partial, items = interp.complete(linetext)
        if not items:
            return 0
        self._registerCompletionImages()
        self.AutoCompSetIgnoreCase(True)
        self.AutoCompSetAutoHide(True)
        self.AutoCompSetSeparator(ord(' '))
        self.AutoCompSetTypeSeparator(ord('?'))
        words = ' '.join('%s?%d' % (n, k) if k else n for n, k in items)
        self.AutoCompShow(len(partial.encode('utf-8')), words)
        return len(items)

    def tabComplete(self, interp, linetext):
        """Complete the identifier before the caret, shell-style.

        A unique match is inserted, otherwise the longest common prefix is
        inserted and, if still ambiguous, a popup lists the candidates.
        Returns False if there was nothing to complete (caller may then
        treat Tab as indentation)."""
        if self.AutoCompActive():
            self.AutoCompComplete()
            return True
        partial, items = interp.complete(linetext)
        if not items:
            return False
        names = [n for n, _ in items]
        common = os.path.commonprefix(names)
        if len(names) == 1:
            self._replacePartial(partial, names[0])
            return True
        if len(common) > len(partial) and \
                common.lower().startswith(partial.lower()):
            self._replacePartial(partial, common)
            partial = common
        self.showCompletions(interp, linetext[:len(linetext) - len(partial)]
                             + partial)
        return True

    def _replacePartial(self, partial, text):
        pos = self.GetCurrentPos()
        nbytes = len(partial.encode('utf-8'))
        self.SetTargetStart(pos - nbytes)
        self.SetTargetEnd(pos)
        self.ReplaceTarget(text)
        self.GotoPos(pos - nbytes + len(text.encode('utf-8')))
