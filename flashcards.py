import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
import json, random

SAVE = Path.home() / '.flashcard_studio.json'
BG='#eef2f7'; INK='#17233d'; MUTED='#64748b'; BLUE='#3959c7'

class Studio:
    def __init__(self, root):
        self.root=root; root.title('Flashcard Studio'); root.geometry('920x680'); root.minsize(680,570); root.configure(bg=BG)
        self.data={'My deck': []}
        try:
            if SAVE.exists(): self.data=json.loads(SAVE.read_text(encoding='utf-8'))
        except (OSError, ValueError): messagebox.showwarning('Storage','Could not read saved decks. Existing file will be backed up before saving.'); self.bad=True
        if not self.data: self.data={'My deck': []}
        self.deck=tk.StringVar(value=next(iter(self.data))); self.index=0; self.flipped=False
        style=ttk.Style(); style.theme_use('clam'); style.configure('TButton',font=('Helvetica',11),padding=9); style.configure('TCombobox',padding=6)
        header=tk.Frame(root,bg=INK,padx=26,pady=18); header.pack(fill='x')
        tk.Label(header,text='FLASHCARD STUDIO',font=('Helvetica',22,'bold'),fg='white',bg=INK).pack(anchor='w')
        tk.Label(header,text='Build your knowledge, one card at a time.',fg='#cbd5e1',bg=INK,font=('Helvetica',11)).pack(anchor='w')
        bar=tk.Frame(root,bg=BG,padx=24,pady=12); bar.pack(fill='x')
        self.combo=ttk.Combobox(bar,textvariable=self.deck,state='readonly',values=list(self.data),width=22); self.combo.pack(side='left'); self.combo.bind('<<ComboboxSelected>>',self.change)
        for label,fn in [('New deck',self.new_deck),('Delete deck',self.delete_deck),('Add card',self.add)]: ttk.Button(bar,text=label,command=fn).pack(side='left',padx=4)
        self.status=tk.Label(root,bg=BG,fg=MUTED,font=('Helvetica',11)); self.status.pack()
        self.progress=ttk.Progressbar(root,maximum=100); self.progress.pack(fill='x',padx=40,pady=(8,12))
        self.card=tk.Frame(root,bg='white',highlightbackground='#d5deed',highlightthickness=1); self.card.pack(fill='both',expand=True,padx=40,pady=4)
        self.side=tk.Label(self.card,bg='white',fg=BLUE,font=('Helvetica',11,'bold')); self.side.pack(pady=(20,5))
        self.content=tk.Text(self.card,bg='white',fg=INK,font=('Helvetica',24,'bold'),wrap='word',relief='flat',borderwidth=0,highlightthickness=0,cursor='hand2',height=4,padx=24,pady=12); self.content.pack(fill='both',expand=True); self.content.tag_configure('center',justify='center'); self.content.bind('<Button-1>',lambda e:self.flip())
        self.hint=tk.Label(self.card,text='Click the card to reveal the other side',bg='white',fg=MUTED,font=('Helvetica',11)); self.hint.pack(pady=14); self.hint.bind('<Button-1>',lambda e:self.flip())
        nav=tk.Frame(root,bg=BG); nav.pack(pady=10)
        for label,fn in [('← Previous',lambda:self.move(-1)),('Flip card',self.flip),('Next →',lambda:self.move(1)),('Shuffle',self.shuffle)]: ttk.Button(nav,text=label,command=fn).pack(side='left',padx=4)
        actions=tk.Frame(root,bg=BG); actions.pack(pady=(0,15))
        for label,fn in [('Needs practice',lambda:self.mark(False)),('Mastered ✓',lambda:self.mark(True)),('Edit card',self.edit),('Delete card',self.delete)]: ttk.Button(actions,text=label,command=fn).pack(side='left',padx=4)
        root.bind('<Left>',lambda e:self.move(-1)); root.bind('<Right>',lambda e:self.move(1)); root.bind('<space>',lambda e:self.flip() if e.widget==root else None)
        self.refresh()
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
        self.hint.config(text='Click to flip • Use arrow keys to navigate' if n else 'Choose Add card to get started')
    def change(self,event=None): self.index=0; self.flipped=False; self.refresh()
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
            if existing is not None: existing.update(keyword=k,answer=a,mastered=False)
            else: self.cards.append({'keyword':k,'answer':a,'mastered':False}); self.index=len(self.cards)-1
            self.flipped=False; self.save(); self.refresh(); win.destroy()
        ttk.Button(win,text='Save flashcard',command=commit).pack(pady=16); key.focus_set()
    def delete(self):
        if self.cards and messagebox.askyesno('Delete card','Delete this flashcard?'): self.cards.pop(self.index); self.flipped=False; self.save(); self.refresh()

if __name__=='__main__':
    root=tk.Tk(); Studio(root); root.mainloop()
