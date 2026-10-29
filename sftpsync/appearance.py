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
        self.track_window(root)
        self.dark=None
        self.apply()
        self.root.after(2000,self.poll)

    def track_window(self,window):
        """Apply captions after each native window is mapped, not only creation."""
        def mapped(event):
            if event.widget is not window:
                return
            def update():
                if window.winfo_exists():
                    self.set_title_bars()
            window.after_idle(update)
            # Tk may finish/recreate its native wrapper after the first idle.
            window.after(100,update)
            window.after(300,update)
        window.bind('<Map>',mapped,add='+')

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
        bg,field,fg,button,border=('#24292e','#24292e','#ffffff','#2f363d','#444d56') if dark else ('#f3f3f3','#ffffff','#171717','#e5e5e5','#aaaaaa')
        style=ttk.Style(self.root)
        style.theme_use(self.dark_theme if dark else self.native_theme)
        if not dark:
            bg=self.native_bg
            self.set_window_colors(bg,field,fg)
            return
        style.configure('.',background=bg,foreground=fg,fieldbackground=field,bordercolor=border,lightcolor=border,darkcolor=border)
        style.configure('TButton',background=button,padding=(8,4),borderwidth=1,relief='flat',lightcolor=button,darkcolor=button)
        style.configure('TFrame',background=bg)
        style.configure('TEntry',borderwidth=1,lightcolor='#1b1f23',darkcolor='#1b1f23',bordercolor=border)
        style.configure('TCombobox',borderwidth=1,lightcolor='#1b1f23',darkcolor='#1b1f23',bordercolor=border)
        # Remove the inherited 3-D field surround rather than recoloring it.
        style.layout('Treeview',[('Treeview.treearea',{'sticky':'nswe'})])
        style.layout('Treeview.Heading',[('Treeheading.padding',{'sticky':'nswe','children':[
            ('Treeheading.image',{'side':'right','sticky':''}),
            ('Treeheading.text',{'sticky':'we'})]})])
        style.map('TButton',background=[('active',border)],foreground=[('disabled','#888888')])
        style.configure('TEntry',fieldbackground=field,foreground=fg,insertcolor=fg)
        style.configure('TCombobox',fieldbackground=field,foreground=fg,arrowcolor=fg)
        style.map('TCombobox',fieldbackground=[('readonly',field)],foreground=[('readonly',fg)],selectbackground=[('readonly',field)],selectforeground=[('readonly',fg)])
        style.configure('Treeview',background=field,fieldbackground=field,foreground=fg)
        style.configure('Treeview',borderwidth=0,relief='flat')
        style.configure('Treeview.Heading',background='#1b1f23',foreground='#c8c9cb',borderwidth=0,relief='flat',padding=(6,5))
        style.map('Treeview',background=[('selected','#0366d6')],foreground=[('selected','#ffffff')])
        style.map('Treeview.Heading',background=[('active',border)])
        style.configure('TNotebook.Tab',background='#1b1f23',foreground='#c8c9cb',padding=(10,5),borderwidth=0,lightcolor=bg,darkcolor=bg)
        style.map('TNotebook.Tab',background=[('selected','#0366d6'),('active',button)],foreground=[('selected',fg),('active',fg)])
        style.configure('TNotebook',borderwidth=0,tabmargins=(0,0,0,0))
        style.configure('Horizontal.TScrollbar',background=button,troughcolor='#1b1f23',bordercolor=bg,lightcolor=button,darkcolor=button,borderwidth=0,arrowsize=14)
        style.map('Horizontal.TScrollbar',background=[('active',border),('pressed',border)])
        self.set_window_colors(bg,field,fg)

    def set_window_colors(self,bg,field,fg):
        self.root.configure(background=bg)
        # Let Windows draw a dark title bar where supported (Windows 10/11).
        if os.name=='nt':
            self.root.after_idle(self.set_title_bars)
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

    def set_title_bars(self):
        try:
            import ctypes
            from ctypes import wintypes
            user32=ctypes.windll.user32
            user32.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
            user32.GetAncestor.restype=wintypes.HWND
            dwm=ctypes.windll.dwmapi.DwmSetWindowAttribute
            dwm.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
            value=ctypes.c_int(bool(self.dark))
            def visit(widget):
                if widget is self.root or widget.winfo_class()=='Toplevel':
                    hwnd=user32.GetAncestor(widget.winfo_id(),2) or widget.winfo_id()
                    if dwm(hwnd,20,ctypes.byref(value),ctypes.sizeof(value))!=0:
                        dwm(hwnd,19,ctypes.byref(value),ctypes.sizeof(value))
                    # Windows 11 permits explicit caption/text/border colors.
                    # Earlier Windows versions safely reject these attributes.
                    for attribute,color in ((35,0x002e2924),(36,0x00ffffff),(34,0x00564d44)):
                        caption=wintypes.DWORD(color if self.dark else 0xffffffff)
                        dwm(hwnd,attribute,ctypes.byref(caption),ctypes.sizeof(caption))
                for child in widget.winfo_children():
                    visit(child)
            visit(self.root)
        except (AttributeError,OSError):
            pass
