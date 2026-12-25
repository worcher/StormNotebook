"""Native, independent editor. Closing the loading overlay never discards edits."""
import ctypes, json, sys
from pathlib import Path
from contextlib import closing
import tkinter as tk
from tkinter import messagebox, ttk
import reader
import i18n
from project_paths import RESOURCES

LANG = i18n.language()
def tr(text):return i18n.translate(text,LANG)

class Editor:
    def __init__(self,root,g,me):
        self.root=root
        self.items={}
        self.photos={}
        try:self.heroSlugs=json.loads((RESOURCES/'hero-portraits.json').read_text(encoding='utf8'))
        except (OSError,ValueError):self.heroSlugs={}
        with closing(reader.db()) as db:
            self.original=dict(db.execute("SELECT id,value FROM tags"))
        roster=sorted([p for p in g['players'] if p[0] and p[0]!=me[0]],key=lambda p:p[3]!=me[3])
        root.title(tr('风暴小本本 · 赛后标签'))
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        scale=min(max(1,root.winfo_fpixels('1i')/96),(sw-80)/860,(sh-140)/610)
        s=lambda x:max(1,round(x*scale))
        w,h=s(860),s(202+46*max(1,len(roster)))
        root.geometry(f"{w}x{h}+{(sw-w)//2}+{max(0,(sh-h)//2-28)}")
        root.minsize(s(715),s(320))
        root.configure(bg='#f4f5fa')
        def font(n,bold=False):return ('Microsoft YaHei UI',-s(n),'bold' if bold else 'normal')
        def label(parent,msg,size=14,fg='#273453',bold=False):
            return tk.Label(parent,text=msg,bg=parent['bg'],fg=fg,font=font(size,bold),anchor='w',padx=0,pady=0)
        head=tk.Frame(root,bg='#19213c',height=s(73))
        head.pack(fill='x')
        outcome=tr('胜利') if me[4]==1 else tr('落败')
        label(head,f"{outcome}   ·   {tr(g['map'])}   ·   {tr(g['mode'])}",19,'#77e4ca' if me[4]==1 else '#ffadc1',True).place(x=s(19),y=s(9))
        label(head,f"{tr('战绩已入库')}     {g['date'][:16]}     {me[1]}   /   {tr(me[2])}",13,'#d6ddf3').place(x=s(20),y=s(42))
        foot=tk.Frame(root,bg='#f4f5fa',height=s(82))
        foot.pack(side='bottom',fill='x')
        self.note=label(foot,tr('多个标签用逗号分开。清空并保存可删除。'),13)
        self.note.place(x=s(18),y=s(13))
        label(foot,tr('Tab 切换玩家　·　Ctrl + S 保存'),12,'#63708a').place(x=s(18),y=s(42))
        def button(x,w,text,cmd,primary=False):
            tk.Button(foot,text=text,command=cmd,relief='flat',font=font(14,True),cursor='hand2',
                      bg='#5948c9' if primary else 'white',fg='white' if primary else '#384567'
                      ).place(relx=1,x=-s(x),y=s(20),width=s(w),height=s(38))
        button(252,90,'Close' if LANG=='en' else '关闭',self.close)
        button(150,131,tr('保存全部并关闭'),lambda:self.save(True),True)
        area=tk.Frame(root,bg='#f4f5fa')
        area.pack(fill='both',expand=True,padx=s(12),pady=s(4))
        head=tk.Frame(area,bg='#f4f5fa',height=s(30));head.pack(fill='x')
        for x,msg in zip((8,59,277,403),('关系','战网昵称 / 账号 ID','本局英雄','个人标签')):
            label(head,tr(msg) if LANG!="en" or msg!="关系" else "Side",13,'#586483').place(x=s(x),y=s(4))
        canvas=tk.Canvas(area,highlightthickness=0,bg='#f4f5fa')
        bar=ttk.Scrollbar(area,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right',fill='y');canvas.pack(fill='both',expand=True)
        body=tk.Frame(canvas,bg='#f4f5fa')
        slot=canvas.create_window((0,0),window=body,anchor='nw')
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(slot,width=e.width))
        body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        root.bind('<MouseWheel>',lambda e:canvas.yview_scroll(-int(e.delta/120),'units'))
        def ensure_visible(row):
            y=row.winfo_y()
            if y<canvas.canvasy(0) or y+row.winfo_height()>canvas.canvasy(canvas.winfo_height()):
                canvas.yview_moveto(y/max(1,body.winfo_height()))
        # 组队标记与赛前浮窗一致：★ 为组队成员，⚪ 为散人，同组同色。
        palette=('#e83ea8','#0f9fd0','#c99a00','#2fae3f','#7b4fd8')
        def member(row,group):
            if group is None:return
            tk.Label(row,text='★' if group else '⚪',bg='white',
                     fg=palette[(group-1)%len(palette)] if group else '#98a4b8',
                     font=('Segoe UI Symbol',-s(13 if group else 10),'bold')).place(x=s(42),y=s(11))
        for p in roster:
            uid,n,hero,team=p[:4]
            group=p[5] if len(p)>5 else None
            ally=team==me[3]
            row=tk.Frame(body,bg='white',height=s(46)-1)
            row.pack(fill='x',pady=(0,1))
            color='#087b68' if ally else '#be385a'
            tk.Frame(row,bg=color).place(x=0,y=0,width=s(3),relheight=1)
            label(row,tr('队友') if ally else ('Foe' if LANG=='en' else '对手'),14,color,True).place(x=s(9),y=s(11))
            member(row,group)
            label(row,n,14,bold=True).place(x=s(59),y=s(2),width=s(211))
            label(row,uid,11,'#63708a').place(x=s(59),y=s(24))
            photo=None
            slug=self.heroSlugs.get(hero,'')
            path=reader.BASE/'assets/heroes/leaderboard'/(slug+'.png')
            if slug and path.is_file():
                try:
                    photo=tk.PhotoImage(master=root,file=str(path))
                    factor=max(1,round(photo.width()/(56*scale)))
                    if factor>1:photo=photo.subsample(factor,factor)
                    self.photos[uid]=photo
                except tk.TclError:
                    photo=None
            if photo:tk.Label(row,image=photo,bg='white',bd=0).place(x=s(277),y=s(9))
            else:label(row,tr(hero),12 if LANG=='en' else 14).place(x=s(277),y=s(11),width=s(123))
            var=tk.StringVar(value=self.original.get(uid,''))
            entry=tk.Entry(row,textvariable=var,font=font(14),relief='flat',highlightthickness=1,
                           highlightbackground='#cdd4e6',highlightcolor='#5948c9',exportselection=False)
            entry.place(x=s(403),y=s(6),relwidth=1,width=-s(415),height=s(32))
            entry.bind('<Control-a>',lambda e:(e.widget.select_range(0,'end'),'break')[-1])
            entry.bind('<FocusIn>',lambda e,r=row:ensure_visible(r))
            self.items[uid]=(n,var)
            var.trace_add('write',lambda *_:self.note.config(text=f'Unsaved edits · {len(self.changes())}' if LANG=='en' else f'待保存 {len(self.changes())} 位玩家',fg='#5948c9'))
        if not roster:label(body,tr('本局没有其他可标记的真人账号')).pack(pady=s(10))
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.bind('<Control-s>',lambda e:self.save(False))
        root.attributes('-topmost',True)
        root.after(12000,lambda:root.attributes('-topmost',False))

    def changes(self):
        return [(uid,self.original.get(uid,''),v.get().strip()) for uid,(_,v) in self.items.items()
                if v.get().strip()!=self.original.get(uid,'')]

    def save(self,exit_after):
        changes=self.changes()
        try:
            with closing(reader.db()) as db:conflicts=reader.save_tags(db,changes)
            if conflicts:
                lines='\n'.join(self.items[k][0]+'   '+(v or tr('（空）')) for k,v in conflicts.items())
                if messagebox.askyesno(tr('标签已变化'),tr('其他窗口已更新以下标签，本次尚未保存。')+'\n\n'+lines+
                    '\n\n'+tr('用本窗口的输入覆盖这些标签并保存吗？'),parent=self.root,default='no'):
                    self.original.update(conflicts)
                    self.save(exit_after)
                return
        except Exception as e:
            messagebox.showerror(tr('未保存'),tr(str(e)),parent=self.root)
            return
        for uid,_,after in changes:self.original[uid]=after
        self.note.config(text=(f'Saved tags · {len(changes)}' if LANG=='en' else f'已保存 {len(changes)} 位玩家的标签') if changes else tr('没有待保存的修改'),fg='#087b68')
        if exit_after:self.root.destroy()

    def close(self):
        if self.changes():
            choice=messagebox.askyesnocancel(tr('未保存的标签'),tr('保存修改后再关闭吗？'),parent=self.root)
            if choice is None:return
            if choice:return self.save(True)
        self.root.destroy()

if __name__=='__main__':
    base,game,me=json.loads(sys.stdin.buffer.read())
    reader.BASE=Path(base)
    ctypes.windll.user32.SetProcessDPIAware()
    window=tk.Tk()
    editor=Editor(window,game,me)
    window.mainloop()
