"""Administrator-only native desktop configuration, isolated from service process."""
import csv
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, font as tkfont
import uuid
from .appearance import Appearance, MODES
from .core import Store
from .security import data_root, protect, unprotect
from .presentation import server_label, server_choices, job_label, local_time, history_display


class UI:
    def __init__(self, smoke_test=False):
        self.smoke_test=smoke_test
        if smoke_test:
            import tempfile
            self._smoke_temp=tempfile.TemporaryDirectory(prefix='SftpSync-UI-test-')
            self.store=Store(self._smoke_temp.name)
            self.store.save({'servers':[{'id':'internal-server-id','name':'Oracle B2B','description':'Cloud exchange','host':'example.invalid','username':'smoke','password':'not-a-real-secret','host_key_mode':'automatic'}],
                             'jobs':[{'id':'internal-job-id','name':'B2B Download','description':'Root TXT files','server':'internal-server-id','direction':'download','mode':'copy','local':str(Path(self._smoke_temp.name)/'files'),'remote':'/B2B','interval':60,'settle':30,'enabled':False}]})
        else:
            self.store=Store(data_root())
        self.cfg=self.store.config()
        self.root = tk.Tk(); self.root.title('SFTP Sync — Management'); self.root.geometry('1100x720'); self.root.minsize(1100,720)
        self.appearance=Appearance(self.root,Path(self._smoke_temp.name)/'appearance.json' if smoke_test else None)
        self.status = tk.StringVar(value='Configure servers, then jobs. Changes apply on the next service scan.')
        ttk.Label(self.root,text='SFTP Sync',font=('Segoe UI',22,'bold')).pack(anchor='w',padx=20,pady=12)
        self.tabs = ttk.Notebook(self.root); self.tabs.pack(fill='both',expand=True,padx=20,pady=10)
        self.servers = self.page('Servers',('name','description','host','port','username','host_key_mode'))
        self.jobs = self.page('Transfer jobs',('name','description','server','direction','mode','enabled','local','remote'))
        self.history = self.page('History',('at','job','event','detail'))
        self.health = self.page('Health',('job','at','ok','detail'))
        serverbar = ttk.Frame(self.servers.master); serverbar.pack(fill='x')
        for label,command in [('Add server',lambda:self.server_dialog()),('Edit selected',lambda:self.server_dialog(self.selected(self.servers))),('Test selected',self.test_server),('Remove selected',lambda:self.remove('servers',self.servers))]:
            ttk.Button(serverbar,text=label,command=command).pack(side='left',padx=5,pady=10)
        jobbar = ttk.Frame(self.jobs.master); jobbar.pack(fill='x')
        for label,command in [('Add job',lambda:self.job_dialog()),('Edit selected',lambda:self.job_dialog(self.selected(self.jobs))),('Remove selected',lambda:self.remove('jobs',self.jobs))]:
            ttk.Button(jobbar,text=label,command=command).pack(side='left',padx=5,pady=10)
        bar = ttk.Frame(self.root); bar.pack(fill='x',padx=20,pady=10)
        ttk.Button(bar,text='Run self-test',command=self.self_test).pack(side='left',padx=10)
        ttk.Button(bar,text='Refresh',command=self.refresh).pack(side='left')
        ttk.Button(bar,text='Export history CSV',command=self.export).pack(side='left',padx=10)
        ttk.Button(bar,text='Clear history',command=self.clear_history).pack(side='left',padx=5)
        self.theme=tk.StringVar(value=self.appearance.mode)
        picker=ttk.Combobox(bar,textvariable=self.theme,values=MODES,state='readonly',width=16)
        picker.pack(side='right',padx=5)
        ttk.Label(bar,text='Theme').pack(side='right')
        def change_theme(event=None):
            try:
                self.appearance.select(self.theme.get())
            except OSError as error:
                self.theme.set(self.appearance.mode)
                messagebox.showerror('Appearance','Could not save appearance preference: '+str(error))
        picker.bind('<<ComboboxSelected>>',change_theme)
        ttk.Label(self.root,textvariable=self.status).pack(anchor='w',padx=20,pady=5)
        self.refresh()
        if smoke_test:
            for mode in ('Dark','Light','Follow Windows'):
                self.appearance.select(mode)
                assert self.appearance.mode==mode
                if mode=='Light':
                    assert ttk.Style(self.root).theme_use()==self.appearance.native_theme
                if mode=='Dark':
                    assert ttk.Style(self.root).theme_use()==self.appearance.dark_theme
                assert json.loads(self.appearance.path.read_text())['theme']==mode
            widths=[self.history.column(c,'width') for c in self.history['columns']]
            self.refresh()
            assert widths==[self.history.column(c,'width') for c in self.history['columns']]
            self.servers.selection_set('internal-server-id')
            assert self.selected(self.servers)=='internal-server-id'
            assert self.servers.item('internal-server-id')['values'][0]=='Oracle B2B'
            assert self.jobs.item('internal-job-id')['values'][0]=='B2B Download'
            for tree in (self.servers,self.jobs,self.history,self.health):
                for col in tree['columns']:
                    assert str(tree.column(col,'anchor'))=='w'
                    assert str(tree.heading(col,'anchor'))=='w'
                    assert tree.column(col,'width') >= 60
                    assert tree.column(col,'stretch')
            assert self.root.minsize()==(1100,720)
            self.appearance.select('Dark')
            self.server_dialog('internal-server-id')
            self.job_dialog('internal-job-id')
            forms=[w for w in self.root.winfo_children() if w.winfo_class()=='Toplevel']
            job_form=next(w for w in forms if w.title()=='Transfer job')
            def descendants(w):
                return [child for c in w.winfo_children() for child in [c]+descendants(c)]
            assert len([w for w in descendants(job_form) if w.winfo_class()=='TCheckbutton'])==3
            assert job_form.minsize()[1]==job_form.winfo_reqheight()
            self.notice('Self-test passed','Isolated appearance check. No configured files were changed.',wait=False)
            self._caption_failure=None
            def check_popup_captions():
                try:
                    import os
                    if os.name=='nt':
                        import ctypes
                        from ctypes import wintypes
                        user32=ctypes.windll.user32
                        user32.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
                        user32.GetAncestor.restype=wintypes.HWND
                        getter=ctypes.windll.dwmapi.DwmGetWindowAttribute
                        getter.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]
                        windows=[self.root]+[w for w in self.root.winfo_children() if w.winfo_class()=='Toplevel']
                        assert len(windows)==4
                        for mode,expected in (('Dark',1),('Light',0)):
                            self.appearance.select(mode)
                            self.appearance.set_title_bars()
                            for window in windows:
                                hwnd=user32.GetAncestor(window.winfo_id(),2)
                                value=ctypes.c_int()
                                if getter(hwnd,20,ctypes.byref(value),ctypes.sizeof(value))==0:
                                    assert value.value==expected, 'Popup caption did not follow '+mode
                except Exception as error:
                    self._caption_failure=error
                finally:
                    self.root.destroy()
            self.root.after(600,check_popup_captions)
        self.root.mainloop()
        if smoke_test:
            self._smoke_temp.cleanup()
            if self._caption_failure:
                raise self._caption_failure
    def notice(self,title,text,wait=True):
        """App-owned notification so both content and caption follow appearance."""
        dialog=tk.Toplevel(self.root)
        dialog.title(title)
        dialog.transient(self.root)
        dialog.configure(background=ttk.Style(self.root).lookup('TFrame','background'))
        dialog.resizable(False,False)
        self.appearance.track_window(dialog)
        body=ttk.Frame(dialog,padding=20)
        body.pack(fill='both',expand=True)
        ttk.Label(body,text=title,font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(0,10))
        ttk.Label(body,text=text,wraplength=440,justify='left').pack(anchor='w')
        button=ttk.Button(body,text='OK',command=dialog.destroy)
        button.pack(anchor='e',pady=(20,0))
        dialog.bind('<Return>',lambda event:dialog.destroy())
        dialog.bind('<Escape>',lambda event:dialog.destroy())
        dialog.update_idletasks()
        x=self.root.winfo_rootx()+max(0,(self.root.winfo_width()-dialog.winfo_reqwidth())//2)
        y=self.root.winfo_rooty()+max(0,(self.root.winfo_height()-dialog.winfo_reqheight())//2)
        dialog.geometry(f'+{x}+{y}')
        dialog.grab_set()
        button.focus_set()
        if wait:
            self.root.wait_window(dialog)
        return dialog

    def self_test(self):
        import threading
        def worker():
            try:
                from .selftest import run
                run(verbose=False)
                self.root.after(0,lambda:self.notice('Self-test passed','Runtime, encryption, database, verified transfer and backup tests passed. No configured files were changed.'))
            except Exception as error:
                detail=type(error).__name__
                self.root.after(0,lambda:self.notice('Self-test failed',detail))
        threading.Thread(target=worker,daemon=True).start()
    def page(self,title,columns):
        frame = ttk.Frame(self.tabs); self.tabs.add(frame,text=title)
        tree = ttk.Treeview(frame,columns=columns,show='headings',height=18)
        for col in columns:
            titles={'at':'Time (local)','ok':'Status','host_key_mode':'Verification','mode':'Action'}
            tree.heading(col,text=titles.get(col,col.title()),anchor='w')
            tree.column(col,anchor='w',minwidth=60,stretch=True)
        scroll = ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
        tree.configure(xscrollcommand=scroll.set)
        tree.pack(fill='both',expand=True); scroll.pack(fill='x')
        return tree
    def fit_columns(self,tree):
        """Measure displayed text in pixels; keep long audit details scrollable."""
        style=ttk.Style(tree)
        body=tkfont.Font(root=self.root,font=style.lookup('Treeview','font') or 'TkDefaultFont')
        heading=tkfont.Font(root=self.root,font=style.lookup('Treeview.Heading','font') or 'TkHeadingFont')
        for col in tree['columns']:
            width=heading.measure(tree.heading(col,'text'))
            for item in tree.get_children():
                value=str(tree.set(item,col))
                width=max(width,max((body.measure(line) for line in value.splitlines()),default=0))
            tree.column(col,width=max(60,min(720,width+28)))

    def selected(self,tree):
        selection = tree.selection()
        return selection[0] if selection else None
    def refresh(self):
        self.cfg = self.store.config()
        with self.store.db() as c:
            health = [dict(r) for r in c.execute('SELECT * FROM health')]
        servers={s['id']:s for s in self.cfg['servers']}
        jobs={j['id']:j for j in self.cfg['jobs']}
        server_rows=[{**s,'name':server_label(s),'host_key_mode':s.get('host_key_mode','pinned')} for s in self.cfg['servers']]
        job_rows=[{**j,'enabled':'Enabled' if j.get('enabled') else 'Disabled','name':job_label(j),'server':('Local folders' if j.get('direction')=='local' else server_label(servers[j['server']]) if j.get('server') in servers else 'Removed server')} for j in self.cfg['jobs']]
        history_rows=[history_display(r,jobs) for r in self.store.history()]
        health_rows=[{**r,'job':job_label(jobs[r['job']]) if r['job'] in jobs else 'Removed job','at':local_time(r['at']),'ok':'Healthy' if r['ok'] else 'Attention'} for r in health]
        for tree,rows in [(self.servers,server_rows),(self.jobs,job_rows),(self.history,history_rows),(self.health,health_rows)]:
            tree.delete(*tree.get_children())
            for row in rows:
                options={'iid':row['id']} if tree in (self.servers,self.jobs) else {}
                tree.insert('', 'end',values=[row.get(k,'') for k in tree['columns']],**options)
            if not getattr(tree,'_columns_fitted',False):
                self.fit_columns(tree)
                tree._columns_fitted=True
    def remove(self,kind,tree):
        ident = self.selected(tree)
        if not ident or not messagebox.askyesno('Remove','Remove selected configuration? Files will remain.'):
            return
        cfg = self.store.config(); cfg[kind] = [x for x in cfg[kind] if x['id'] != ident]
        self.save(cfg)
    def save(self,cfg):
        try:
            self.store.save(cfg); self.refresh(); return True
        except Exception as e:
            messagebox.showerror('Configuration',str(e)); return False
    def form(self,title,fields,initial,save,extras=None):
        dialog=tk.Toplevel(self.root)
        dialog.configure(background=ttk.Style(self.root).lookup('TFrame','background'))
        dialog.title(title)
        dialog.transient(self.root)
        dialog.grab_set()
        self.appearance.track_window(dialog)
        values={}; controls={}; groups={}
        compact=title=='Transfer job'
        for i,(key,label,choices,secret) in enumerate(fields):
            group=('Timing' if key in ('interval','settle') else 'Transfer' if key in ('direction','mode') else 'Options' if key in ('recursive','timestamp','enabled') else None) if compact else None
            if group:
                if group not in groups:
                    box=ttk.Frame(dialog)
                    box.grid(row=i,column=0,columnspan=2,sticky='ew',padx=10,pady=4)
                    groups[group]=box
                parent=groups[group]
                column=len(parent.winfo_children())
                row=0
            else:
                parent=dialog; column=0; row=i
            var=tk.StringVar(value=str(initial.get(key,''))); values[key]=var
            if choices==['False','True']:
                entry=ttk.Checkbutton(parent,text=label,variable=var,onvalue='True',offvalue='False')
                entry.grid(row=row,column=column,columnspan=2 if not group else 1,sticky='w',padx=(0,24) if group else 10,pady=6)
                label_widget=entry
            else:
                label_widget=ttk.Label(parent,text=label)
                label_widget.grid(row=row,column=column,sticky='w',padx=(0,6) if group else 10,pady=3)
                if choices:
                    entry=ttk.Combobox(parent,textvariable=var,values=choices,state='readonly',width=14 if group else 45)
                else:
                    entry=ttk.Entry(parent,textvariable=var,show='*' if secret else '',width=9 if group else 45)
                entry.grid(row=row,column=column+1,sticky='ew',padx=(0,12) if group else 10,pady=3)
                parent.columnconfigure(column+1,weight=1)
            controls[key]=(label_widget,entry)
        dialog.columnconfigure(1,weight=1)
        def submit():
            try:
                if save({k:v.get() for k,v in values.items()}):
                    dialog.destroy()
            except Exception as e:
                messagebox.showerror(title,str(e),parent=dialog)
        if extras:
            extras(dialog,values,len(fields),controls)
        ttk.Button(dialog,text='Save',command=submit).grid(row=len(fields)+(1 if extras else 0),column=0,columnspan=2,pady=12)
        dialog.update_idletasks()
        width=max(620,dialog.winfo_reqwidth())
        height=dialog.winfo_reqheight()
        dialog.geometry(f'{width}x{height}')
        dialog.minsize(width,height)
    def server_dialog(self,ident=None):
        original = next((s for s in self.cfg['servers'] if s['id']==ident),{})
        initial = dict(original); initial.update(password='',passphrase=''); initial.setdefault('port',22)
        initial.setdefault('host_key_mode','pinned' if original else 'automatic')
        fields = [(k,label,None,secret) for k,label,secret in [
            ('host','Hostname',False),('port','Port',False),('username','SFTP username',False),
            ('fingerprint','Trusted host SHA256 fingerprint',False),('key_path','Private key absolute path (optional)',False),
            ('password','Password (blank keeps saved value)',True),('passphrase','Key passphrase (blank keeps saved value)',True),
            ('review_date','Credential review due (YYYY-MM-DD)',False)]]
        fields[0:0]=[('name','Server name',None,False),('description','Description (optional)',None,False)]
        fields.insert(4,('host_key_mode','Server verification',['automatic','pinned'],False))
        def save(v):
            if v.get('review_date'):
                import datetime
                datetime.date.fromisoformat(v['review_date'])
            v['id'] = original.get('id',uuid.uuid4().hex[:12]); v['port'] = int(v['port'])
            for k in ('password','passphrase'):
                v[k] = protect(v[k]) if v[k] else original.get(k,'')
            cfg = self.store.config(); cfg['servers'] = [s for s in cfg['servers'] if s['id']!=v['id']]+[v]
            return self.save(cfg)
        def extras(dialog,values,row,controls):
            bar=ttk.Frame(dialog); bar.grid(row=row,column=0,columnspan=2,sticky='ew',padx=10,pady=8)
            button=ttk.Button(bar,text='Get fingerprint'); button.pack(side='left',padx=5)
            note=tk.StringVar(value='Password login: leave private key and key passphrase blank.')
            ttk.Label(bar,textvariable=note,wraplength=470).pack(side='left',padx=5)
            def update_mode(*_):
                automatic=values['host_key_mode'].get()=='automatic'
                for widget in controls['fingerprint']:
                    widget.grid_remove() if automatic else widget.grid()
                if automatic:
                    button.pack_forget()
                    note.set('Automatic: no key prompts; server identity is not verified. Password login needs no private key.')
                else:
                    button.pack(side='left',padx=5,before=bar.winfo_children()[1])
                    note.set('Pinned: verify and save a SHA256 fingerprint. Changed keys are rejected.')
            values['host_key_mode'].trace_add('write',update_mode)
            update_mode()
            if self.smoke_test:
                values['host_key_mode'].set('pinned')
                values['host_key_mode'].set('automatic')
            def discover():
                host=values['host'].get().strip()
                try:
                    port=int(values['port'].get())
                    if not host or not 1<=port<=65535:
                        raise ValueError()
                except ValueError:
                    messagebox.showerror('Get fingerprint','Enter the hostname and a valid port first.',parent=dialog)
                    return
                button.configure(state='disabled'); note.set('Reading SSH host key. No password is sent...')
                def display(result,error):
                    if not dialog.winfo_exists():
                        return
                    button.configure(state='normal')
                    if error:
                        note.set('Could not read the server key.')
                        messagebox.showerror('Get fingerprint','Unable to contact the SSH server: '+error,parent=dialog)
                        return
                    # A changed field while scanning must not pin a different endpoint.
                    if values['host_key_mode'].get()!='pinned':
                        return
                    if values['host'].get().strip()!=host or values['port'].get()!=str(port):
                        note.set('Server details changed. Get the fingerprint again.'); return
                    pin=result['fingerprint']
                    existing=values['fingerprint'].get().strip()
                    change='This differs from the fingerprint currently entered.\n\n' if existing and existing!=pin else ''
                    text=(change+f"Server: {host}:{port}\nKey: {result['algorithm']} ({result['bits']} bits)\n\n{pin}\n\n"
                          'Compare this with your trusted WinSCP session or the fingerprint supplied by your provider. '
                          'Reading a key alone does not verify the server.\n\nHave you verified it and want to use this fingerprint?')
                    if messagebox.askyesno('Verify server identity',text,parent=dialog,default='no'):
                        values['fingerprint'].set(pin); note.set('Fingerprint selected. Click Save, then Test selected.')
                    else:
                        note.set('Fingerprint was not changed.')
                def worker():
                    from .remote import scan_fingerprint
                    try:
                        result=scan_fingerprint(host,port); error=None
                    except Exception as exc:
                        result=None; error=type(exc).__name__
                    if self.root.winfo_exists():
                        self.root.after(0,lambda:display(result,error))
                import threading
                threading.Thread(target=worker,daemon=True).start()
            button.configure(command=discover)
        self.form('SFTP server',fields,initial,save,extras=extras)
    def job_dialog(self,ident=None):
        original = next((j for j in self.cfg['jobs'] if j['id']==ident),{})
        initial = {'direction':'download','mode':'copy','interval':60,'settle':30,'pattern':'*','enabled':'False','timestamp':'False','recursive':'False',**original}
        choices=server_choices(self.cfg['servers'])
        choices={'Local folders (no SFTP server)': '', **choices}
        initial['server']=next((label for label,value in choices.items() if value==original.get('server')),'')
        fields = [('name','Job name',None,False),('description','Description (optional)',None,False),
            ('server','Server',list(choices),False),
            ('direction','Direction',['upload','download','local'],False),('mode','Action',['copy','move','mirror'],False),
            ('local','Local source (or download target)',None,False),('remote','Remote path / local destination',None,False),
            ('backup','Local backup path (optional)',None,False),('pattern','File pattern (*, *.txt, text.txt)',None,False),
            ('recursive','Include subfolders',['False','True'],False),
            ('prefix','Destination filename prefix',None,False),('timestamp','Add date/time to filename (UTC)',['False','True'],False),
            ('interval','Scan interval (seconds)',None,False),('settle','Minimum source age (seconds)',None,False),
            ('enabled','Enable scheduled transfers',['False','True'],False)]
        def save(v):
            if v['server'] not in choices:
                raise ValueError('Select a server or Local folders')
            if v['direction']=='local':
                v['server']='Local folders (no SFTP server)'
            elif not choices[v['server']]:
                raise ValueError('Choose an SFTP server for uploads and downloads')
            v['server']=choices[v['server']]
            v['id'] = original.get('id',uuid.uuid4().hex[:12])
            for k in ('interval','settle'):
                v[k] = int(v[k])
            for k in ('enabled','timestamp','recursive'):
                v[k] = v[k]=='True'
            cfg = self.store.config(); cfg['jobs'] = [j for j in cfg['jobs'] if j['id']!=v['id']]+[v]
            return self.save(cfg)
        self.form('Transfer job',fields,initial,save)
    def test_server(self):
        ident = self.selected(self.servers)
        s = next((s for s in self.cfg['servers'] if s['id']==ident),None)
        if not s:
            return
        # Worker avoids freezing the management interface during network timeouts.
        import threading
        def work():
            import paramiko
            from .remote import create_client
            client = create_client(s)
            try:
                client.connect(s['host'],port=s['port'],username=s['username'],password=unprotect(s['password']) if s.get('password') else None,key_filename=s.get('key_path') or None,passphrase=unprotect(s['passphrase']) if s.get('passphrase') else None,allow_agent=False,look_for_keys=False,timeout=30,auth_timeout=30,banner_timeout=30)
                channel=client.open_sftp(); channel.close()
                result='Authentication and SFTP verified'+(' (pinned server identity)' if s.get('host_key_mode','pinned')=='pinned' else ' (automatic server verification)')
            except Exception as e:
                result='Connection failed: '+type(e).__name__
            finally:
                client.close()
            self.root.after(0,lambda:self.status.set(result))
        threading.Thread(target=work,daemon=True).start()
    def clear_history(self):
        if not messagebox.askyesno(
                'Clear history',
                'Delete all entries from the History tab?\n\n'
                'This cannot be undone. Transfer tracking, backup records, '
                'daily audit log files, servers and jobs will be preserved.\n\n'
                'Export history CSV first if you need an archive.',
                parent=self.root,default='no'):
            return
        try:
            count=self.store.clear_history()
            self.refresh()
            self.status.set(f'Cleared {count} history entries. Transfer tracking and backups were preserved.')
        except Exception as error:
            messagebox.showerror('Clear history',str(error),parent=self.root)

    def export(self):
        filename = filedialog.asksaveasfilename(defaultextension='.csv')
        if filename:
            with open(filename,'w',newline='',encoding='utf-8-sig') as f:
                writer = csv.DictWriter(f,fieldnames=['at','job','event','detail']); writer.writeheader()
                jobs={j['id']:j for j in self.store.config()['jobs']}
                for raw in self.store.history():
                    row=history_display(raw,jobs)
                    writer.writerow({k: "'"+str(v) if str(v).startswith(('=','+','-','@')) else v for k,v in row.items()})
