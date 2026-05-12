import sublime
import sublime_plugin
import json
import threading
import sys
import os

# For local development/manual install:
lib_path = os.path.join(os.path.dirname(__file__), "lib")
if lib_path not in sys.path:
    sys.path.append(lib_path)

try:
    import websockets
    import asyncio
except ImportError:
    websockets = None

class NovaCibesRunCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        if not websockets:
            sublime.error_message("NovaCibes Error: 'websockets' library not found.\n\nIf installing via Package Control, ensure dependencies are loaded. If manual, run: pip install websockets -t ./lib")
            return

        self.view.window().show_input_panel(
            "Hugging Face Token:", 
            "", 
            self.on_token_received, 
            None, None
        )

    def on_token_received(self, token):
        if not token:
            sublime.status_message("Run cancelled.")
            return
        code = self.view.substr(sublime.Region(0, self.view.size()))
        threading.Thread(target=self.run_async, args=(token, code)).start()

    def run_async(self, token, code):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(self.execute_on_hf(token, code))

    async def execute_on_hf(self, token, code):
        window = sublime.active_window()
        self.output_view = window.create_output_panel("novacibes_console")
        self.output_view.set_read_only(False)
        
        settings = self.output_view.settings()
        settings.set("color_scheme", "Packages/Color Scheme - Default/Monokai.sublime-color-scheme")
        settings.set("line_numbers", False)
        settings.set("gutter", True)
        
        window.run_command("show_panel", {"panel": "output.novacibes_console"})
        self.log("📡 Connecting to NovaCibes Runner...\n")

        uri = "wss://novacibes-python-running-api.hf.space/ws"
        headers = {"Authorization": f"Bearer {token}"}

        try:
            async with websockets.connect(uri, extra_headers=headers) as websocket:
                self.log("✅ Connected. Executing...\n" + ("-"*40) + "\n")
                payload = {"type": "run", "session_id": "sublime-session", "code": code}
                await websocket.send(json.dumps(payload))

                async for message in websocket:
                    data = json.loads(message)
                    if data.get("type") in ["stdout", "stderr"]:
                        self.log(data["output"])
                    elif data.get("type") == "error":
                        self.log(f"\n[ERROR]: {data['output']}\n")
        except Exception as e:
            self.log(f"\n[CONNECTION FAILED]: {str(e)}\n")

    def log(self, text):
        sublime.set_timeout(lambda: self.output_view.run_command("append", {"characters": text}), 0)
