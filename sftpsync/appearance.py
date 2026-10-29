"""Desktop appearance, independent of service configuration and credentials."""
import json
import os
from pathlib import Path
from tkinter import ttk

MODES=('Follow Windows','Light','Dark')


def windows_dark():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
            return winreg.QueryValueEx(key,'AppsUseLightTheme')[0]==0
    except (ImportError,OSError):
        return False


class Appearance:
    def __init__(self,root,preferences=None):
        self.root=root
        self.path=Path(preferences) if preferences else Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SftpSync'/'appearance.json'
        try:
            mode=json.loads(self.path.read_text(encoding='utf-8')).get('theme')
        except (OSError,ValueError,AttributeError):
            mode=None
        self.mode=mode if mode in MODES else MODES[0]
        style=ttk.Style(root)
        self.native_theme=style.theme_use()
        # Keep the original Windows theme completely untouched for light mode.
        self.dark_theme='sftpsync-dark'
        if self.dark_theme not in style.theme_names():
            style.theme_create(self.dark_theme,parent='clam')
        self.native_bg=style.lookup('TFrame','background') or root.cget('background')
        self.native_button_padding=style.lookup('TButton','padding') or (3,3)
        self.native_tab_padding=style.lookup('TNotebook.Tab','padding') or (4,2)
        self.dark=None
        self.apply()
        self.root.after(2000,self.poll)

    def select(self,mode):
        if mode not in MODES:
            raise ValueError('Unknown appearance')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        pending=self.path.with_suffix('.tmp')
        pending.write_text(json.dumps({'theme':mode}),encoding='utf-8')
        pending.replace(self.path)
        self.mode=mode
        self.apply()

    def poll(self):
        self.apply()
        self.root.after(2000,self.poll)

    def apply(self):
        dark=self.mode=='Dark' or (self.mode=='Follow Windows' and windows_dark())
        if dark==self.dark:
            return
        self.dark=dark
        bg,field,fg,button,border=('#202020','#292929','#f3f3f3','#333333','#555555') if dark else ('#f3f3f3','#ffffff','#171717','#e5e5e5','#aaaaaa')
        style=ttk.Style(self.root)
        style.theme_use(self.dark_theme if dark else self.native_theme)
        if not dark:
            bg=self.native_bg
            self.set_window_colors(bg,field,fg)
            return
        style.configure('.',background=bg,foreground=fg,fieldbackground=field,bordercolor=border,lightcolor=border,darkcolor=border)
        style.configure('TButton',background=button,padding=self.native_button_padding,borderwidth=1,relief='flat')
        style.map('TButton',background=[('active',border)],foreground=[('disabled','#888888')])
        style.configure('TEntry',fieldbackground=field,foreground=fg,insertcolor=fg)
        style.configure('TCombobox',fieldbackground=field,foreground=fg,arrowcolor=fg)
        style.map('TCombobox',fieldbackground=[('readonly',field)],foreground=[('readonly',fg)],selectbackground=[('readonly',field)],selectforeground=[('readonly',fg)])
        style.configure('Treeview',background=field,fieldbackground=field,foreground=fg)
        style.configure('Treeview',borderwidth=0,relief='flat')
        style.configure('Treeview.Heading',background=button,foreground=fg,borderwidth=0,relief='flat',padding=(3,0))
        style.map('Treeview',background=[('selected','#005a9e')],foreground=[('selected','#ffffff')])
        style.map('Treeview.Heading',background=[('active',border)])
        style.configure('TNotebook.Tab',background=button,foreground=fg,padding=self.native_tab_padding,borderwidth=0)
        style.map('TNotebook.Tab',background=[('selected',field)],foreground=[('selected',fg)])
        style.configure('TNotebook',borderwidth=0,tabmargins=(0,0,0,0))
        style.configure('Horizontal.TScrollbar',borderwidth=0,arrowsize=14)
        self.set_window_colors(bg,field,fg)

    def set_window_colors(self,bg,field,fg):
        self.root.configure(background=bg)
        self.root.option_add('*TCombobox*Listbox.background',field)
        self.root.option_add('*TCombobox*Listbox.foreground',fg)
        self.root.option_add('*TCombobox*Listbox.selectBackground','#005a9e')
        self.root.option_add('*TCombobox*Listbox.selectForeground','#ffffff')
        def windows(widget):
            if widget.winfo_class()=='Toplevel':
                widget.configure(background=bg)
            for child in widget.winfo_children():
                windows(child)
        windows(self.root)
