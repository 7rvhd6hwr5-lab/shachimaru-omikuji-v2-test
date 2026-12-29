class AdminActions:
    def __init__(self, queue, delivery, licenses):
        self.queue, self.delivery, self.licenses = queue, delivery, licenses
    def execute(self, guild, actor, owner, roles, action, selected=None, channel=None):
        if not self.licenses.is_admin(actor,guild,owner,roles):
            raise PermissionError('管理者権限または認証がありません。')
        rows=self.queue.waiting(guild)
        ids=[r['id'] for r in rows]
        if action=='refresh': return rows
        if action=='resume':
            if not channel: raise ValueError('投稿先がありません')
            return 0
        if action=='all':
            if not channel: raise ValueError('投稿先がありません')
            return self.delivery.approve(guild,None,channel)
        if selected not in ids: raise ValueError('対象が変更されました。更新してください。')
        if action=='approve':
            if not channel: raise ValueError('投稿先がありません')
            return self.delivery.approve(guild,selected,channel)
        if action=='reject': return self.queue.reject(guild,selected)
        if action in ('up','down'):
            p=ids.index(selected); q=p+(-1 if action=='up' else 1)
            if 0<=q<len(ids):
                ids[p],ids[q]=ids[q],ids[p]; self.queue.reorder(guild,ids); return 1
            return 0
        raise ValueError('不明な操作')
