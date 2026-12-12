class HostAdapter:
    def __init__(self, _args=None):
        pass

    def profile(self):
        return {'name': 'codex', 'message_meta_key': '', 'supports_new_conversation': False}

    def tool_ui_meta(self, _title):
        return {'openai/ui': {'preferredModelDisplayMode': 'fullscreen'}}
