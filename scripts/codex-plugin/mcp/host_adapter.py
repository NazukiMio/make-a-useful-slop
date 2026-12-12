from web_server import BrowserHost


class HostAdapter(BrowserHost):
    name = 'codex'

    def profile(self):
        return {'name': self.name, 'message_meta_key': '', 'supports_new_conversation': False, 'panel': 'web'}
