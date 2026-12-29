"""Crust combines the shell and filling into one control."""

__author__ = "Patrick K. O'Brien <pobrien@orbtech.com>"

import sys

import wx
import wx.lib.agw.flatnotebook as fnb
from wxutils import flatnotebook
from wxutils.colors import register_darkdetect

from . import dispatcher, frame
from .filling import Filling
from .shell import Shell, HELP_TEXT
from .version import version
from .theme import LIGHT, DARK


class Crust(wx.SplitterWindow):
    """Crust based on SplitterWindow."""

    name = 'Crust'
    sashoffset = 300

    def __init__(self, parent, id=-1, pos=wx.DefaultPosition,
                 size=wx.DefaultSize, style=wx.SP_3D|wx.SP_LIVE_UPDATE,
                 name='Crust Window', aeval=None, rootObject=None, rootLabel=None,
                 rootIsNamespace=True,
                 startupScript=None, execStartupScript=True,
                 *args, **kwds):
        """Create Crust instance."""
        wx.SplitterWindow.__init__(self, parent, id, pos, size, style, name)

        # Turn off the tab-traversal style that is automatically
        # turned on by wx.SplitterWindow.  We do this because on
        # Windows the event for Ctrl-Enter is stolen and used as a
        # navigation key, but the Shell window uses it to insert lines.
        style = self.GetWindowStyle()
        self.SetWindowStyle(style & ~wx.TAB_TRAVERSAL)

        self.shell = Shell(parent=self,  aeval=aeval,
                           startupScript=startupScript,
                           execStartupScript=execStartupScript,
                           *args, **kwds)

        self.editor = self.shell
        if rootObject is None:
            rootObject = self.shell.interp.symtable
        # wxutils' flatnotebook follows the system Dark / Light mode itself.
        self.notebook = flatnotebook(self, style=fnb.FNB_X_ON_TAB)

        self.filling = Filling(parent=self.notebook,
                               rootObject=rootObject,
                               rootLabel=rootLabel,
                               rootIsNamespace=rootIsNamespace)
        self.calltip = Calltip(parent=self.notebook)
        self.sessionlisting = SessionListing(parent=self.notebook)

        self.notebook.AddPage(page=self.calltip, text='Help')
        self.notebook.AddPage(page=self.filling, text='Symbols')
        self.notebook.AddPage(page=self.sessionlisting, text='History')

        dispatcher.connect(receiver=self._showCalltipTab,
                           signal='Shell.showCalltipTab')



        # Initialize in an unsplit mode, and check later after loading
        # settings if we should split or not.
        self.shell.Hide()
        self.notebook.Hide()
        self.Initialize(self.shell)
        self._shouldsplit = True
        # wx.CallAfter(self._CheckShouldSplit)
        self.SetMinimumPaneSize(150)

        self.Bind(wx.EVT_SIZE, self.SplitterOnSize)
        self.Bind(wx.EVT_SPLITTER_SASH_POS_CHANGED, self.OnChanged)
        self.Bind(wx.EVT_SPLITTER_DCLICK, self.OnSashDClick)
        register_darkdetect(self.onDarkMode)

    def onDarkMode(self, is_dark=None):
        mode = DARK if is_dark else LIGHT
        self.calltip.SetForegroundColour(mode['calltip_fg'])
        self.calltip.SetBackgroundColour(mode['calltip_bg'])
        self.sessionlisting.SetForegroundColour(mode['fg'])
        self.sessionlisting.SetBackgroundColour(mode['bg'])
        self.sessionlist.Refresh()
        self.calltip.Refresh()


    def _CheckShouldSplit(self):
        if self._shouldsplit:
            self.SplitHorizontally(self.shell, self.notebook, -self.sashoffset)
            self.lastsashpos = self.GetSashPosition()
        else:
            self.lastsashpos = -1
        self.issplit = self.IsSplit()

    def ToggleTools(self):
        """Toggle the display of the filling and other tools"""
        if self.issplit:
            self.Unsplit()
        else:
            self.SplitHorizontally(self.shell, self.notebook, -self.sashoffset)
            self.lastsashpos = self.GetSashPosition()
        self.issplit = self.IsSplit()

    def ToolsShown(self):
        return self.issplit

    def OnChanged(self, event):
        """update sash offset from the bottom of the window"""
        self.sashoffset = self.GetSize().height - event.GetSashPosition()
        self.lastsashpos = event.GetSashPosition()
        event.Skip()

    def OnSashDClick(self, event):
        self.Unsplit()
        self.issplit = False

    # Make the splitter expand the top window when resized
    def SplitterOnSize(self, event):
        splitter = event.GetEventObject()
        sz = splitter.GetSize()
        splitter.SetSashPosition(sz.height - self.sashoffset, True)
        event.Skip()


    def LoadSettings(self, config):
        self.shell.LoadSettings(config)
        self.filling.LoadSettings(config)

        pos = config.ReadInt('Sash/CrustPos', 400)
        wx.CallAfter(self.SetSashPosition, pos)
        def _updateSashPosValue():
            sz = self.GetSize()
            self.sashoffset = sz.height - self.GetSashPosition()
        wx.CallAfter(_updateSashPosValue)
        self.issplit = config.ReadInt('Sash/IsSplit', True)
        if not self.issplit:
            self._shouldsplit = False

    def SaveSettings(self, config):
        self.shell.SaveSettings(config)
        self.filling.SaveSettings(config)

        if self.lastsashpos != -1:
            config.WriteInt('Sash/CrustPos', self.lastsashpos)
        config.WriteInt('Sash/IsSplit', self.issplit)

    def _showCalltipTab(self, sender=None):
        """Bring the Calltip tab to the front (explicit hint requests)."""
        if self and self.notebook:
            self.notebook.SetSelection(self.calltip.nbTab)

# TODO: Switch this to a editwindow.EditWindow
class Calltip(wx.TextCtrl):
    """Text control containing the most recent shell calltip."""

    def __init__(self, parent=None, id=-1,ShellClassName='Shell'):
        style = (wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2)
        wx.TextCtrl.__init__(self, parent, id, style=style)

        self.ShellClassName=ShellClassName
        dispatcher.connect(receiver=self.display, signal=self.ShellClassName+'.calltip')

        dispatcher.connect(receiver=self._help, signal='Shell.Help')

        dispatcher.connect(receiver=self._fontsizer, signal='FontIncrease')
        dispatcher.connect(receiver=self._fontsizer, signal='FontDecrease')

        df = self.GetFont()
        self.SetFont(wx.Font(df.GetPointSize(), wx.FONTFAMILY_TELETYPE,
                             wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))


    def _fontsizer(self, signal, event=None):
        font = self.GetFont()
        delta = 1 if signal == 'FontIncrease' else -1
        font.SetPointSize(font.GetPointSize() + delta)
        self.SetFont(font)

    def _help(self, signal, command=None, **kws):
        calltip = None
        if command is None:
            calltip = HELP_TEXT
        else:
            if hasattr(command, '__doc__'):
                calltip = command.__doc__
            else:
                try:
                    calltip = command.__docstring__
                except Exception:
                    pass
        if calltip is None:
            calltip = f'No help available for {command}'
        self.display(calltip)

    def display(self, calltip, force=False):
        """Receiver for this.calltip signal.

        Brings this tab to the front unless ``canSwitch`` (if set) says the
        current tab should be left alone and ``force`` is not given."""
        if not self:
            dispatcher.disconnect(receiver=self.display, signal=self.ShellClassName+'.calltip')
            return

        ## self.SetValue(calltip)  # Caused refresh problem on Windows.
        self.Clear()
        self.AppendText(calltip)
        self.SetInsertionPoint(0)
        # Whenever a calltip is filled in, bring this tab to the front.
        nb = self.GetParent()
        allowed = force or getattr(self, 'canSwitch', None) is None \
            or self.canSwitch()
        if (calltip and allowed and hasattr(self, 'nbTab')
                and nb.GetSelection() != self.nbTab):
            nb.SetSelection(self.nbTab)


# TODO: Switch this to a editwindow.EditWindow
class SessionListing(wx.TextCtrl):
    """Text control containing all commands for session."""

    def __init__(self, parent=None, id=-1,ShellClassName='Shell'):
        style = (wx.TE_MULTILINE | wx.TE_READONLY |
                 wx.TE_RICH2 | wx.TE_DONTWRAP)
        wx.TextCtrl.__init__(self, parent, id, style=style)
        self.ShellClassName = ShellClassName
        dispatcher.connect(receiver=self.addHistory,
                           signal=self.ShellClassName+".addHistory")
        dispatcher.connect(receiver=self.clearHistory,
                           signal=self.ShellClassName+".clearHistory")
        dispatcher.connect(receiver=self.loadHistory,
                           signal=self.ShellClassName+".loadHistory")
        dispatcher.connect(receiver=self._fontsizer, signal='FontIncrease')
        dispatcher.connect(receiver=self._fontsizer, signal='FontDecrease')

        df = self.GetFont()
        self.SetFont(wx.Font(df.GetPointSize(), wx.FONTFAMILY_TELETYPE,
                             wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_BOLD))


    def _fontsizer(self, signal, event=None):
        font = self.GetFont()
        delta = 1 if signal == 'FontIncrease' else -1
        font.SetPointSize(font.GetPointSize() + delta)
        self.SetFont(font)



    def _disconnect(self):
        dispatcher.disconnect(receiver=self.addHistory,
                           signal=self.ShellClassName+".addHistory")
        dispatcher.disconnect(receiver=self.clearHistory,
                           signal=self.ShellClassName+".clearHistory")
        dispatcher.disconnect(receiver=self.loadHistory,
                           signal=self.ShellClassName+".loadHistory")


    def loadHistory(self, history):
        # preload the existing history, if any
        if not self:
            self._disconnect()
            return
        hist = history[:]
        hist.reverse()
        self.SetValue('\n'.join(hist) + '\n')
        self.SetInsertionPointEnd()

    def addHistory(self, command):
        if not self:
            self._disconnect()
            return
        if command:
            self.SetInsertionPointEnd()
            self.AppendText(command + '\n')

    def clearHistory(self):
        if not self:
            self._disconnect()
            return
        self.SetValue("")


class CrustFrame(frame.Frame, frame.ShellFrameMixin):
    """Frame containing all the PyCrust components."""

    name = 'CrustFrame'


    def __init__(self, parent=None, id=-1, title='PyCrust',
                 pos=wx.DefaultPosition, size=wx.DefaultSize,
                 style=wx.DEFAULT_FRAME_STYLE,
                 rootObject=None, rootLabel=None, rootIsNamespace=True,
                 config=None, dataDir=None,   *args, **kwds):
        """Create CrustFrame instance."""
        frame.Frame.__init__(self, parent, id, title, pos, size, style,
                             shellName='PyCrust')
        frame.ShellFrameMixin.__init__(self, config, dataDir)

        if size == wx.DefaultSize:
            self.SetSize((800, 600))

        intro = f'Crust {version}: Python Shell'

        self.SetStatusText(intro.replace('\n', ', '))
        self.crust = Crust(parent=self, intro=intro,
                           rootObject=rootObject,
                           rootLabel=rootLabel,
                           rootIsNamespace=rootIsNamespace,
                           startupScript=self.startupScript,
                           execStartupScript=self.execStartupScript,
                           *args, **kwds)
        self.shell = self.crust.shell

        # Override the filling so that status messages go to the status bar.
        self.crust.filling.tree.setStatusText = self.SetStatusText

        # Override the shell so that status messages go to the status bar.
        self.shell.setStatusText = self.SetStatusText

        self.shell.SetFocus()
        self.LoadSettings()


    def OnClose(self, event):
        """Event handler for closing."""
        self.SaveSettings()
        self.crust.shell.destroy()
        self.Destroy()


    def OnAbout(self, event):
        """Display an About window."""
        title = 'About PyCrust'
        text = f'PyCrust {version}\n\n' + \
               'Yet another Python shell, only flakier.\n\n' + \
               'Half-baked by Patrick K. O\'Brien,\n' + \
               'the other half is still in the oven.\n\n' + \
               'Platform: %s\n' % sys.platform + \
               'Python Version: %s\n' % sys.version.split()[0] + \
               'wxPython Version: %s\n' % wx.VERSION_STRING + \
               ('\t(%s)\n' % ", ".join(wx.PlatformInfo[1:]))
        dialog = wx.MessageDialog(self, text, title,
                                  wx.OK | wx.ICON_INFORMATION)
        dialog.ShowModal()
        dialog.Destroy()


    def ToggleTools(self):
        """Toggle the display of the filling and other tools"""
        return self.crust.ToggleTools()

    def ToolsShown(self):
        return self.crust.ToolsShown()

    def OnHelp(self, event):
        """Show a help dialog."""
        frame.ShellFrameMixin.OnHelp(self, event)

    def LoadSettings(self):
        if self.config is not None:
            frame.ShellFrameMixin.LoadSettings(self)
            frame.Frame.LoadSettings(self, self.config)
            self.crust.LoadSettings(self.config)


    def SaveSettings(self, force=False):
        if self.config is not None:
            frame.ShellFrameMixin.SaveSettings(self,force)
            if self.autoSaveSettings or force:
                frame.Frame.SaveSettings(self, self.config)
                self.crust.SaveSettings(self.config)


    def DoSaveSettings(self):
        if self.config is not None:
            self.SaveSettings(force=True)
            self.config.Flush()
