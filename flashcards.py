import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
import json, random, sys, ctypes


def mac_active_probe():
    if sys.platform != "darwin": return None
    try:
        objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        appkit = ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        address = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
        send_object = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(address)
        send_bool = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(address)
        app = send_object(objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication"))
        selector = objc.sel_registerName(b"isActive")
        if not app: return None
        def active():
            _keep_alive = (objc, appkit)
            return bool(send_bool(app, selector))
        return active
    except (OSError, AttributeError, TypeError):
        return None


SAVE = Path.home() / '.flashcard_studio.json'
BG='#eef2f7'; INK='#17233d'; MUTED='#64748b'; BLUE='#3959c7'

class Studio:
    def __init__(self, root):
        self.root=root; root.title('Flashcard Studio'); root.geometry(f'920x{min(850, root.winfo_screenheight()-100)}'); root.minsize(680,600); root.configure(bg=BG)
        self.data={'My deck': []}
        try:
            if SAVE.exists(): self.data=json.loads(SAVE.read_text(encoding='utf-8'))
        except (OSError, ValueError): messagebox.showwarning('Storage','Could not read saved decks. Existing file will be backed up before saving.'); self.bad=True
        if not self.data: self.data={'My deck': []}
        self.deck=tk.StringVar(value=next(iter(self.data))); self.index=0; self.flipped=False
        style=ttk.Style(); style.theme_use('clam'); style.configure('TButton',font=('Helvetica',11),padding=7); style.map('TButton',background=[('pressed','#b9c9ec'),('active','#e0e8fa')]); style.configure('TCombobox',padding=6)
        header=tk.Frame(root,bg=INK,padx=26,pady=18); header.pack(fill='x')
        tk.Label(header,text='FLASHCARD STUDIO',font=('Helvetica',22,'bold'),fg='white',bg=INK).pack(anchor='w')
        tk.Label(header,text='Build your knowledge, one card at a time.',fg='#cbd5e1',bg=INK,font=('Helvetica',11)).pack(anchor='w')
        self.lockdown=False
        self.focus_controls=tk.Frame(header,bg=INK)
        self.focus_controls.place(relx=1,rely=0.5,anchor='e')
        self.lock_button=ttk.Button(self.focus_controls,text='Lockdown mode',command=self.enable_lockdown)
        self.quit_button=ttk.Button(self.focus_controls,text='Quit app',command=self.quit_app)
        self.quit_button.pack(side='left')
        self.root.bind('<FocusOut>',self.check_focus,add='+')
        self.root.bind('<Unmap>',self.check_focus,add='+')
        self.focus_job=None
        self.native_active=mac_active_probe()
        root.protocol('WM_DELETE_WINDOW',self.quit_app)
        self.tabs=ttk.Notebook(root); self.tabs.pack(fill='both',expand=True,padx=12,pady=8)
        self.library=tk.Frame(self.tabs,bg=BG); self.study=tk.Frame(self.tabs,bg=BG)
        self.learning=tk.Frame(self.tabs,bg=BG)
        self.tabs.add(self.library,text='Deck library'); self.tabs.add(self.learning,text='Learning / Archery'); self.tabs.add(self.study,text='Study & Dungeon Run')
        self.build_library()
        bar=tk.Frame(self.study,bg=BG,padx=24,pady=12); bar.pack(fill='x')
        self.combo=ttk.Combobox(bar,textvariable=self.deck,state='readonly',values=list(self.data),width=22); self.combo.pack(side='left'); self.combo.bind('<<ComboboxSelected>>',self.change)
        self.lock_button=ttk.Button(bar,text='Lockdown mode',command=self.enable_lockdown); self.lock_button.pack(side='right')
        self.lock_warning=tk.Label(self.study,bg=BG,fg='#a12640',text='Lockdown: switching away from the app instantly kills the player.',wraplength=650); self.lock_warning.pack()
        self.status=tk.Label(self.study,bg=BG,fg=MUTED,font=('Helvetica',11)); self.status.pack()
        self.progress=ttk.Progressbar(self.study,maximum=100); self.progress.pack(fill='x',padx=40,pady=(8,12))
        self.card=tk.Frame(self.study,bg='white',highlightbackground='#d5deed',highlightthickness=1); self.card.pack(fill='both',expand=True,padx=40,pady=4)
        self.side=tk.Label(self.card,bg='white',fg=BLUE,font=('Helvetica',11,'bold')); self.side.pack(pady=(8,3))
        self.content=tk.Text(self.card,bg='white',fg=INK,font=('Helvetica',24,'bold'),wrap='word',relief='flat',borderwidth=0,highlightthickness=0,cursor='hand2',height=2,padx=24,pady=6); self.content.pack(fill='both',expand=True); self.content.tag_configure('center',justify='center')
        self.hint=tk.Label(self.card,text='Enter your answer in the dungeon below',bg='white',fg=MUTED,font=('Helvetica',11)); self.hint.pack(pady=5)
        self.game=Dungeon(self)
        self.game.panel.pack_configure(side='bottom',before=self.card)
        self.archery=Archery(self)
        self.tabs.bind("<<NotebookTabChanged>>",self.tab_changed)
        self.refresh()
    def enable_lockdown(self):
        if self.lockdown or self.tabs.select()!=str(self.study): return
        if not messagebox.askyesno('Lockdown mode', 'Enter dungeon lockdown? Switching away from the app instantly kills the player. Quit the app to exit lockdown. System shortcuts remain available.',parent=self.root): return
        try:
            self.root.attributes('-fullscreen',True)
            self.root.attributes('-topmost',True)
        except tk.TclError:
            for attribute in ('-fullscreen','-topmost'):
                try: self.root.attributes(attribute,False)
                except tk.TclError: pass
            messagebox.showwarning('Lockdown mode','Full-screen focus mode is not supported by this window manager.',parent=self.root)
            return
        self.lockdown=True
        self.tabs.tab(self.library,state='disabled'); self.tabs.tab(self.learning,state='disabled')
        self.check_focus()
        self.lock_button.configure(text='Lockdown active',state='disabled')
    def check_focus(self,event=None):
        if not self.lockdown: return
        if event is not None and event.type == tk.EventType.Unmap and event.widget is not self.root: return
        if self.focus_job is not None: return
        self.focus_job=self.root.after(100,self.verify_focus)
    def app_is_active(self):
        try:
            if self.root.state() in ('iconic','withdrawn'): return False
            if self.native_active is not None: return self.native_active()
            return self.root.focus_displayof() is not None
        except tk.TclError:
            return False
    def verify_focus(self):
        self.focus_job=None
        if not self.lockdown: return
        if not self.app_is_active() and self.game.active and not self.game.waiting:
            self.game.monster=self.game.player
            self.game.round_end('YOU DIED — screen switched!')
            self.game.feedback.config(text='Lockdown violation. Return to the app to begin the next round.')
            self.game.draw()
        self.focus_job=self.root.after(100,self.verify_focus)
    def quit_app(self):
        self.root.destroy()
    def build_library(self):
        tk.Label(self.library,text='YOUR DECK LIBRARY',bg=BG,fg=INK,font=('Helvetica',20,'bold')).pack(anchor='w',padx=24,pady=(20,4))
        tk.Label(self.library,text='Prepare your flashcards at your own pace. Select a deck to view its contents.',bg=BG,fg=MUTED).pack(anchor='w',padx=24)
        body=tk.Frame(self.library,bg=BG); body.pack(fill='both',expand=True,padx=24,pady=18)
        left=tk.Frame(body,bg=BG); left.pack(side='left',fill='both',padx=(0,12))
        right=tk.Frame(body,bg=BG); right.pack(side='left',fill='both',expand=True)
        self.deck_list=ttk.Treeview(left,columns=('count','accuracy'),show='tree headings',selectmode='browse',height=12)
        self.deck_list.heading('#0',text='Deck'); self.deck_list.heading('count',text='Cards'); self.deck_list.column('#0',width=150); self.deck_list.column('count',width=55,anchor='center'); self.deck_list.heading('accuracy',text='Accuracy'); self.deck_list.column('accuracy',width=95,anchor='center'); self.deck_list.pack(fill='both',expand=True)
        self.deck_list.bind('<<TreeviewSelect>>',self.library_select)
        for label,fn in [('New deck',self.new_deck),('Delete deck',self.delete_deck)]: ttk.Button(left,text=label,command=fn).pack(fill='x',pady=4)
        self.library_title=tk.Label(right,bg=BG,fg=INK,font=('Helvetica',16,'bold')); self.library_title.pack(anchor='w',pady=(0,8))
        table=tk.Frame(right); table.pack(fill='both',expand=True)
        self.card_list=ttk.Treeview(table,columns=('key','answer','status'),show='headings',selectmode='browse')
        for col,label,width in [('key','Keyword',130),('answer','Phrase / definition',210),('status','Status',85)]: self.card_list.heading(col,text=label); self.card_list.column(col,width=width,minwidth=55)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.card_list.yview); self.card_list.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); self.card_list.pack(fill='both',expand=True)
        self.card_list.bind('<Double-1>',lambda e:self.library_edit())
        row=tk.Frame(right,bg=BG); row.pack(fill='x',pady=8)
        for label,fn in [('Add card',self.add),('Edit',self.library_edit),('Delete',self.library_delete)]: ttk.Button(row,text=label,command=fn).pack(side='left',padx=2)
        ttk.Button(right,text='Learn this deck / Archery',command=lambda:self.tabs.select(self.learning)).pack(fill='x',pady=4)
        ttk.Button(right,text='Study this deck / Dungeon Run',command=lambda:self.tabs.select(self.study)).pack(fill='x',pady=4)
    def deck_accuracy(self,name):
        correct=sum(c.get("correct_attempts",0) for c in self.data[name])
        wrong=sum(c.get("wrong_attempts",0) for c in self.data[name])
        return f"{correct/(correct+wrong):.1%}" if correct+wrong else "Not tested"
    def refresh_library(self):
        names=list(self.data)
        # Avoid rebuilding the deck list on ordinary card flips.
        existing=self.deck_list.get_children()
        if [self.deck_list.item(i,'text') for i in existing]!=names:
            self.deck_list.delete(*existing)
            for i,name in enumerate(names): self.deck_list.insert('','end',iid=str(i),text=name,values=(len(self.data[name]),self.deck_accuracy(name)))
        else:
            for i,name in enumerate(names): self.deck_list.item(str(i),values=(len(self.data[name]),self.deck_accuracy(name)))
        target=str(names.index(self.deck.get()))
        if self.deck_list.selection()!=(target,): self.deck_list.selection_set(target)
        self.library_title.config(text=f'{self.deck.get()}  •  {len(self.cards)} cards')
        rows=[(c['keyword'],c['answer'].replace('\n',' '),'Mastered' if c['mastered'] else 'Practice') for c in self.cards]
        signature=(self.deck.get(),tuple(rows))
        if getattr(self,'_library_signature',None)!=signature:
            self.card_list.delete(*self.card_list.get_children())
            for i,row in enumerate(rows): self.card_list.insert('','end',iid=str(i),values=row)
            self._library_signature=signature
        if self.cards and self.card_list.selection()!=(str(self.index),): self.card_list.selection_set(str(self.index))
    def library_select(self,event=None):
        selected=self.deck_list.selection()
        if selected:
            name=self.deck_list.item(selected[0],'text')
            if name in self.data and name!=self.deck.get(): self.deck.set(name); self.change()
    def library_edit(self):
        selected=self.card_list.selection()
        if selected: self.index=int(selected[0]); self.edit()
    def library_delete(self):
        selected=self.card_list.selection()
        if selected: self.index=int(selected[0]); self.delete()
    def tab_changed(self,event=None):
        if self.tabs.select()!=str(self.study) and self.game.active:
            self.game.finish('Run ended — return to start again.','You can prepare decks without a running timer.')
        if self.tabs.select()==str(self.learning): self.archery.refresh(); self.archery.draw()
        else: self.archery.cancel(); self.archery.refresh()
    @property
    def cards(self): return self.data[self.deck.get()]
    def save(self):
        try:
            if getattr(self,'bad',False) and SAVE.exists(): SAVE.rename(SAVE.with_suffix('.broken.json')); self.bad=False
            temp=SAVE.with_suffix('.tmp'); temp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf-8'); temp.replace(SAVE)
        except OSError as e: messagebox.showerror('Save failed',str(e))
    def refresh(self):
        n=len(self.cards); mastered=sum(c['mastered'] for c in self.cards); self.index=min(self.index,max(0,n-1))
        self.status.config(text=f'{self.deck.get()}   •   Card {self.index+1 if n else 0} of {n}   •   {mastered} mastered'); self.progress['value']=100*mastered/n if n else 0
        c=self.cards[self.index] if n else None
        self.side.config(text=('ANSWER' if self.flipped else 'KEYWORD')+('   •   MASTERED' if c and c['mastered'] else '') if c else 'YOUR STUDY SPACE')
        self.content.config(state='normal'); self.content.delete('1.0','end'); self.content.insert('1.0',c['answer' if self.flipped else 'keyword'] if c else 'Add your first flashcard','center'); self.content.config(state='disabled')
        self.hint.config(text='Enter your answer below' if n else 'Add cards in the Deck Library')
        self.refresh_library()
        if not self.game.active and getattr(self.game,"preview_key",None)!=(self.deck.get(),n):
            self.game.preview_key=(self.deck.get(),n); self.game.exit_tile=2+2*n; self.game.player=2; self.game.monster=0; self.game.total=0; self.game.draw()
    def change(self,event=None):
        if hasattr(self,'game') and self.game.active: self.game.finish('Deck changed','Start a new session with this deck.')
        self.index=0; self.flipped=False; self.refresh()
        if hasattr(self,'archery'): self.archery.reset()
    def flip(self):
        if self.cards: self.flipped=not self.flipped; self.refresh()
    def move(self,delta):
        if self.cards: self.index=(self.index+delta)%len(self.cards); self.flipped=False; self.refresh()
    def shuffle(self): random.shuffle(self.cards); self.change(); self.save()
    def mark(self,value):
        if self.cards: self.cards[self.index]['mastered']=value; self.save(); self.refresh()
    def new_deck(self):
        name=simpledialog.askstring('New deck','Deck name:',parent=self.root)
        if not name or not name.strip(): return
        name=name.strip()
        if name in self.data: messagebox.showinfo('Deck exists','Choose a different name.'); return
        self.data[name]=[]; self.combo.config(values=list(self.data)); self.deck.set(name); self.change(); self.save()
    def delete_deck(self):
        if not messagebox.askyesno('Delete deck','Delete this deck and all its cards?'): return
        del self.data[self.deck.get()]
        if not self.data: self.data['My deck']=[]
        self.combo.config(values=list(self.data)); self.deck.set(next(iter(self.data))); self.change(); self.save()
    def add(self): self.editor()
    def edit(self):
        if self.cards: self.editor(self.cards[self.index])
    def editor(self,existing=None):
        win=tk.Toplevel(self.root); win.title('Edit card' if existing else 'New flashcard'); win.geometry('540x400'); win.configure(bg=BG); win.transient(self.root); win.grab_set()
        tk.Label(win,text='Keyword',bg=BG,fg=INK,font=('Helvetica',13,'bold')).pack(anchor='w',padx=22,pady=(18,5)); key=ttk.Entry(win,font=('Helvetica',14)); key.pack(fill='x',padx=22)
        tk.Label(win,text='Associated phrase or definition',bg=BG,fg=INK,font=('Helvetica',13,'bold')).pack(anchor='w',padx=22,pady=(16,5)); answer=tk.Text(win,wrap='word',font=('Helvetica',13),height=6); answer.pack(fill='both',expand=True,padx=22)
        if existing: key.insert(0,existing['keyword']); answer.insert('1.0',existing['answer'])
        def commit():
            k=key.get().strip(); a=answer.get('1.0','end-1c').strip()
            if not k or not a: messagebox.showwarning('Missing text','Enter both a keyword and a phrase.',parent=win); return
            if existing is not None:
                if (k,a)!=(existing['keyword'],existing['answer']):
                    existing.update(keyword=k,answer=a,mastered=False,correct_attempts=0,wrong_attempts=0)
            else: self.cards.append({'keyword':k,'answer':a,'mastered':False}); self.index=len(self.cards)-1
            self.flipped=False; self.save(); self.refresh(); win.destroy()
        ttk.Button(win,text='Save flashcard',command=commit).pack(pady=16); key.focus_set()
    def delete(self):
        if self.cards and messagebox.askyesno('Delete card','Delete this flashcard?'): self.cards.pop(self.index); self.flipped=False; self.save(); self.refresh()

class Dungeon:
    """Real-time escape game using a snapshot of the selected deck."""
    def __init__(self, studio):
        self.studio=studio
        self.active=False; self.waiting=False; self.player=2; self.monster=0; self.total=0; self.timer=None; self.exit_tile=2+2*len(studio.cards)
        self.panel=tk.Frame(studio.study,bg='#171c30',padx=18,pady=10)
        self.panel.pack(fill='x',padx=40,pady=(0,12))
        top=tk.Frame(self.panel,bg='#171c30'); top.pack(fill='x')
        tk.Label(top,text='DUNGEON RUN  /  ESCAPE THE SHADOW',bg='#171c30',fg='#f5d58b',font=('Helvetica',12,'bold')).pack(side='left')
        ttk.Button(top,text='Start / restart',command=self.start).pack(side='right')
        self.canvas=tk.Canvas(self.panel,height=92,bg='#222a40',highlightthickness=0)
        self.canvas.pack(fill='x',pady=5); self.canvas.bind('<Configure>',lambda e:self.draw())
        self.question=tk.Label(self.panel,text='Start a run using your current deck.',bg='#171c30',fg='white',font=('Helvetica',13,'bold'),wraplength=560,justify='left'); self.question.pack(anchor='w')
        self.session_status=tk.Label(self.panel,bg='#171c30',fg='#f5d58b'); self.session_status.pack(anchor='w')
        row=tk.Frame(self.panel,bg='#171c30'); row.pack(fill='x',pady=5)
        self.entry=ttk.Entry(row,font=('Helvetica',12),state='disabled'); self.entry.pack(side='left',fill='x',expand=True)
        self.entry.bind('<Return>',lambda e:self.submit())
        self.button=ttk.Button(row,text='Answer',command=self.submit,state='disabled'); self.button.pack(side='left',padx=(8,0))
        self.feedback=tk.Label(self.panel,text='Correct: move 2 tiles. Monster moves 1 tile per step for the first word, then 2; starts at 3.3 seconds per step and accelerates during each chase.',bg='#171c30',fg='#cbd5e1',wraplength=560,justify='left'); self.feedback.pack(anchor='w')
        self._wrap_width=0
        self.panel.bind('<Configure>',self.resize_labels)
    def resize_labels(self,event):
        width=max(200,event.width-40)
        if width!=self._wrap_width:
            self._wrap_width=width
            for widget in (self.question,self.feedback): widget.configure(wraplength=width)
    def draw(self):
        c=self.canvas; c.delete('all'); w=max(c.winfo_width(),100)
        visible=min(self.exit_tile+1,13); start=max(0,min(self.player-3,self.exit_tile+1-visible)); step=(w-36)/visible
        for i in range(start,start+visible):
            x=18+(i-start)*step
            c.create_rectangle(x,8,x+step-2,74,fill='#303b54' if i%2 else '#29334b',outline='#414d65')
            c.create_line(x,49,x+step-2,49,fill='#46516a')
        def pos(i): return 18+(i-start+.5)*step
        x=pos(self.exit_tile); c.create_rectangle(x-9,20,x+9,64,fill='#b98a43',outline='#f5d58b',width=2); c.create_oval(x+3,40,x+6,43,fill='white',outline='')
        x=pos(self.monster); c.create_polygon(x-13,52,x-12,29,x-5,35,x,22,x+5,35,x+12,29,x+13,52,fill='#d15b75',outline=''); c.create_oval(x-7,38,x-3,42,fill='white',outline=''); c.create_oval(x+3,38,x+7,42,fill='white',outline='')
        x=pos(self.player); c.create_oval(x-7,20,x+7,34,fill='#f5d58b',outline=''); c.create_polygon(x,32,x-10,52,x+10,52,fill='#62c5b4',outline=''); c.create_line(x,49,x-8,63,x,49,x+8,63,fill='#e2e8f0',width=3)
        if self.exit_tile>=start+visible: c.create_text(w-20,15,text='→',fill='#f5d58b',font=('Helvetica',14,'bold'))
        if self.monster<start: c.create_text(12,40,text='←',fill='#d15b75',font=('Helvetica',14,'bold'))
        c.create_text(w/2,84,text=f'ESCAPE  {self.player}/{self.exit_tile}     •     Correct answers: {self.total}     •     Monster: {self.monster}',fill='#e2e8f0',font=('Helvetica',10))
    def start(self):
        if not self.studio.cards:
            self.feedback.config(text='Add at least one flashcard before starting.'); return
        self.cancel_timer()
        self.deck=self.studio.deck.get(); self.pool=[(c['keyword'],c['answer']) for c in self.studio.cards]; self.queue=[]
        self.exit_tile=2+2*len(self.pool)
        self.stats=[[0,0] for _ in self.pool]; self.round=1; self.waiting=False; self.first_word=True
        self.player=2; self.monster=0; self.total=0; self.active=True
        self.entry.config(state='normal'); self.button.config(state='normal'); self.feedback.config(text='First word: monster moves 1 tile per step. After your first answer: 2 tiles per step.'); self.next_question(); self.draw(); self.entry.focus_set(); self.schedule_tick()
    def cancel_timer(self):
        if self.timer is not None:
            self.studio.root.after_cancel(self.timer)
            self.timer=None
    def monster_interval(self):
        return max(800, 3300 - 300*(self.round-1) - 150*self.monster)
    def monster_stride(self):
        return 1 if self.first_word else 2
    def schedule_tick(self):
        self.timer=self.studio.root.after(self.monster_interval(),self.tick)
    def tick(self):
        self.timer=None
        if not self.active or self.waiting: return
        self.monster=min(self.exit_tile,self.monster+self.monster_stride())
        self.update_status()
        if self.monster>=self.player:
            self.round_end("Caught! A new chase starts in 3 seconds.")
        else:
            self.schedule_tick()
        self.draw()
    def next_question(self):
        if not self.queue:
            self.queue=[i for i,stat in enumerate(self.stats) if stat[0]<2]; random.shuffle(self.queue)
        self.current_id=self.queue.pop(); self.current=self.pool[self.current_id]
        self.studio.index=self.current_id; self.studio.flipped=False; self.studio.refresh()
        self.question.config(text=f'{self.deck}  •  {self.current[0]}'); self.entry.delete(0,'end')
        self.update_status()
    def update_status(self):
        done=sum(c>=2 for c,w in self.stats)
        self.session_status.config(text=f'Round {self.round}  •  Monster: {self.monster_interval()/1000:g}s/step ({self.monster_stride()} tiles)  •  Cards learned: {done}/{len(self.pool)}  •  Correct recalls: {sum(min(c,2) for c,w in self.stats)}/{2*len(self.pool)}')
    @staticmethod
    def normalize(s): return ' '.join(s.casefold().split())
    def submit(self):
        if not self.active or self.waiting: return
        answer=self.entry.get()
        if not answer.strip(): return
        self.first_word=False
        correct=self.normalize(answer)==self.normalize(self.current[1])
        self.stats[self.current_id][0 if correct else 1]+=1
        card=self.studio.data[self.deck][self.current_id]
        field="correct_attempts" if correct else "wrong_attempts"
        card[field]=card.get(field,0)+1
        self.studio.save(); self.studio.refresh_library()
        if correct:
            self.player=min(self.exit_tile,self.player+2); self.total+=1; msg='Correct! You sprint forward.'
        else:
            msg='Incorrect. Correct answer: '+self.current[1]
        self.feedback.config(text=msg); self.update_status()
        if all(c>=2 for c,w in self.stats):
            self.finish('SESSION COMPLETE — every card answered correctly twice!',msg)
            self.summary()
        elif self.player>=self.exit_tile:
            self.round_end('Escaped! Next chase starts in 3 seconds.')
        else:
            self.next_question()
        self.draw()
    def round_end(self,title):
        self.cancel_timer(); self.waiting=True
        self.question.config(text=title); self.entry.config(state='disabled'); self.button.config(state='disabled')
        self.timer=self.studio.root.after(3000,self.resume_round)
    def resume_round(self):
        self.timer=None
        if not self.active: return
        if self.studio.lockdown and not self.studio.app_is_active():
            self.timer=self.studio.root.after(300,self.resume_round); return
        self.round+=1; self.player=2; self.monster=0; self.waiting=False; self.first_word=True
        self.queue=[]; self.entry.config(state='normal'); self.button.config(state='normal')
        self.feedback.config(text=f'Monster moves every {self.monster_interval()/1000:g} seconds per step initially. First word: 1 tile per step; later: 2 tiles.')
        self.next_question(); self.draw(); self.entry.focus_set(); self.schedule_tick()
    def summary(self):
        win=tk.Toplevel(self.studio.root); win.title('Session results'); win.geometry('720x440'); win.configure(bg=BG)
        correct=sum(c for c,w in self.stats); wrong=sum(w for c,w in self.stats)
        tk.Label(win,text='SESSION COMPLETE',bg=BG,fg=INK,font=('Helvetica',22,'bold')).pack(pady=(20,5))
        tk.Label(win,text=f'Overall accuracy: {correct}/{correct+wrong} ({correct/(correct+wrong):.1%})  •  Every card recalled twice',bg=BG,fg=MUTED).pack(pady=8)
        frame=tk.Frame(win); frame.pack(fill='both',expand=True,padx=20,pady=10)
        table=ttk.Treeview(frame,columns=('key','correct','wrong','ratio'),show='headings')
        for col,label,width in [('key','Keyword',260),('correct','Correct',90),('wrong','Incorrect',90),('ratio','Accuracy',140)]:
            table.heading(col,text=label); table.column(col,width=width)
        scroll=ttk.Scrollbar(frame,orient='vertical',command=table.yview); table.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); table.pack(fill='both',expand=True)
        for (key,answer),(c,w) in zip(self.pool,self.stats): table.insert('','end',values=(key,c,w,f'{c}/{c+w} ({c/(c+w):.1%})'))
        ttk.Button(win,text='Close summary',command=win.destroy).pack(pady=12)
    def finish(self,title,msg):
        self.cancel_timer(); self.active=False; self.waiting=False; self.question.config(text=title); self.feedback.config(text=msg); self.entry.config(state='disabled'); self.button.config(state='disabled')

class Archery:
    def __init__(self, studio):
        self.s=studio; self.frame=studio.learning; self.i=0; self.flipped=False; self.job=None; self.flight=None; self.hits=0; self.completed=set()
        top=tk.Frame(self.frame,bg=BG); top.pack(fill='x',padx=24,pady=10)
        tk.Label(top,text='ARCHERY RANGE  /  LEARNING MODE',bg=BG,fg=INK,font=('Helvetica',16,'bold')).pack(side='left')
        self.combo=ttk.Combobox(top,textvariable=studio.deck,state='readonly',width=18); self.combo.pack(side='right'); self.combo.bind('<<ComboboxSelected>>',studio.change)
        self.status=tk.Label(self.frame,bg=BG,fg=MUTED); self.status.pack()
        self.completion=tk.Label(self.frame,bg=BG,fg="#26734d",font=("Helvetica",12,"bold"),wraplength=620); self.completion.pack(pady=(3,0))
        self.canvas=tk.Canvas(self.frame,height=220,bg='#a9c9d5',highlightthickness=0); self.canvas.pack(fill='x',padx=24,pady=8); self.canvas.bind('<Configure>',lambda e:self.draw())
        row=tk.Frame(self.frame,bg=BG); row.pack(side='bottom',pady=10)
        self.prev=ttk.Button(row,text='Previous',command=self.previous); self.prev.pack(side='left',padx=5)
        self.flip_button=ttk.Button(row,text='Flip card',command=self.flip); self.flip_button.pack(side='left',padx=5)
        self.next=ttk.Button(row,text='Next  /  Shoot arrow',command=self.shoot); self.next.pack(side='left',padx=5)
        self.side=tk.Label(self.frame,bg='white',fg=BLUE,font=('Helvetica',11,'bold')); self.side.pack(fill='x',padx=24)
        self.text=tk.Text(self.frame,height=2,wrap='word',bg='white',fg=INK,font=('Helvetica',21,'bold'),relief='flat',padx=15,pady=10,cursor='hand2'); self.text.pack(fill='both',expand=True,padx=24); self.text.tag_configure('center',justify='center'); self.text.bind('<Button-1>',lambda e:self.flip())
        self.refresh()
    def reset(self):
        self.cancel(); self.i=0; self.flipped=False; self.hits=0; self.completed.clear(); self.refresh(); self.draw()
    def cancel(self):
        if self.job is not None: self.s.root.after_cancel(self.job); self.job=None
        self.flight=None
    def refresh(self):
        self.combo.config(values=list(self.s.data)); n=len(self.s.cards); self.i=min(self.i,max(0,n-1)); card=self.s.cards[self.i] if n else None
        self.status.config(text=f'Card {self.i+1 if n else 0} of {n}   •   Targets hit: {self.hits}   •   No timer — learn at your own pace')
        finished = n > 0 and all(id(c) in self.completed for c in self.s.cards)
        self.completion.config(text='All cards viewed! Great work — you can review again or try Dungeon Run.' if finished else '')
        self.side.config(text='ANSWER' if self.flipped else 'KEYWORD')
        self.text.config(state='normal'); self.text.delete('1.0','end'); self.text.insert('1.0',card['answer' if self.flipped else 'keyword'] if card else 'Add cards in the Deck Library','center'); self.text.config(state='disabled')
        self.next.config(text='Next' if card is not None and id(card) in self.completed else 'Next  /  Shoot arrow')
        for b in (self.prev,self.flip_button,self.next): b.config(state='normal' if n and self.flight is None else 'disabled')
    def flip(self):
        if self.s.cards and self.flight is None: self.flipped=not self.flipped; self.refresh()
    def previous(self):
        if self.s.cards and self.flight is None: self.i=(self.i-1)%len(self.s.cards); self.flipped=False; self.refresh()
    def shoot(self):
        if not self.s.cards or self.flight is not None: return
        if id(self.s.cards[self.i]) in self.completed:
            self.i=(self.i+1)%len(self.s.cards); self.flipped=False; self.refresh(); return
        self.flight=0; self.refresh(); self.animate()
    def animate(self):
        self.job=None; self.draw()
        if self.flight>=1:
            self.completed.add(id(self.s.cards[self.i])); self.hits+=1; self.i=(self.i+1)%len(self.s.cards); self.flipped=False; self.flight=None; self.refresh(); self.draw(); return
        self.flight=min(1,self.flight+.045); self.job=self.s.root.after(25,self.animate)
    def draw(self):
        c=self.canvas; c.delete('all'); w=max(c.winfo_width(),100); h=max(c.winfo_height(),100); x=w*.5; y=h*.42
        c.create_rectangle(0,0,w,h,fill='#a9c9d5',outline=''); c.create_polygon(0,h*.48,w*.18,h*.22,w*.34,h*.48,w*.65,h*.18,w,h*.48,fill='#6e9291',outline=''); c.create_rectangle(0,h*.48,w,h,fill='#718b52',outline='')
        c.create_polygon(w*.12,h,w*.43,h*.49,w*.57,h*.49,w*.88,h,fill='#c5ad7c',outline='')
        for a in (.1,.9):
            for k in range(4):
                xx=w*a+(k-1.5)*w*.045; yy=h*(.55+k*.075); c.create_line(xx,yy,xx,yy-26,fill='#65523c',width=5); c.create_oval(xx-19,yy-49,xx+19,yy-15,fill='#355e48',outline='')
        r=min(w*.09,h*.25); c.create_line(x-r*.6,y+r*.7,x-r*.8,h*.68,x+r*.8,h*.68,x+r*.6,y+r*.7,fill='#755339',width=5)
        for scale,color in [(1,'#f5e9cf'),(.8,'#26384b'),(.6,'#5595bd'),(.4,'#bd5149'),(.2,'#f5cb54')]:
            q=r*scale; c.create_oval(x-q,y-q,x+q,y+q,fill=color,outline='')
        # Foreground bow, viewed from the archer's position.
        bx=w*.27; by=h*.88; c.create_arc(bx-48,by-75,bx+48,by+75,start=-90,extent=180,style='arc',outline='#70472c',width=8); c.create_line(bx,by-75,bx-18,by,bx,by+75,fill='#eee4d1',width=2)
        # Keep the previous shot embedded while the next arrow is in flight.
        if self.hits:
            c.create_line(x-9,y+10,x,y,fill='#f7e4b0',width=3,arrow='last')
        if self.flight is not None:
            t=self.flight; ax=bx+(x-bx)*t; ay=by+(y-by)*t; length=65*(1-t)+9; c.create_line(ax-length*.65,ay+length*.75,ax,ay,fill='#f7e4b0',width=max(2,int(5*(1-t))),arrow='last')
        elif self.hits:
            c.create_text(x,y-r-12,text='nailed it',fill='#243b31',font=('Helvetica',12,'bold'))
        c.create_text(12,12,anchor='nw',text='PRACTICE RANGE',fill='#243b31',font=('Helvetica',10,'bold'))


if __name__=='__main__':
    root=tk.Tk(); Studio(root); root.mainloop()
