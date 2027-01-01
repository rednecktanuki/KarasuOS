"""Run with: python3 -m unittest tests/test_karasu.py"""
import http.server, json, os, pty, re, subprocess, sys, tempfile, threading, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "overlay/usr/bin/karasu"
SEEN = []


class Fake(http.server.BaseHTTPRequestHandler):
    reply = "Try nmtui."

    def log_message(self, *a): pass

    def send(self, code, obj, **h):
        b = json.dumps(obj).encode()
        self.send_response(code)
        for k, v in h.items(): self.send_header(k, v)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer k1": return self.send(401, {})
        self.send(200, {"data": []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(body)
        if Fake.reply == "redirect": return self.send(302, {}, Location="http://example.com/")
        assert body["stream"] and body["chat_template_kwargs"] == {"enable_thinking": False}
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        r = Fake.reply
        for bit in [None] + [r[i:i + 3] for i in range(0, len(r), 3)]:
            d = {"role": "assistant"} if bit is None else {"content": bit}
            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": d}]}).encode() + b"\n\n"); self.wfile.flush()
        self.wfile.write(b'data: {"choices": [], "usage": {}}\n\ndata: [DONE]\n\n')


class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=c.s.serve_forever, daemon=True).start()
        c.url = f"http://127.0.0.1:{c.s.server_port}"

    @classmethod
    def tearDownClass(c): c.s.shutdown(); c.s.server_close()

    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.addCleanup(self.d.cleanup)
        self.env = {"PATH": os.environ["PATH"], "HOME": self.d.name, "LANG": "C.UTF-8",
                    "KARASU_SHARE": str(ROOT / "overlay/usr/share/karasuos"),
                    "http_proxy": "http://127.0.0.1:1"}
        Fake.reply = "Try nmtui."; SEEN.clear()

    def conf(self, url=None, key="k1", mode=0o600):
        f = Path(self.d.name, ".config/karasu/config.ini"); f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"[server]\nurl={url or self.url}\nkey={key}\nmodel=m\n"); f.chmod(mode)

    def run_(self, *a, **k):
        return subprocess.run([sys.executable, TOOL, *a], env=self.env, capture_output=True, text=True, timeout=30, **k)

    def test_offline_help(self):
        for q, want in {"wifi": "nmtui", "wi-fi not working": "nmtui", "install an app": "xbps-install",
                        "update": "karasu-update", "open ports": "nft list", "disk full": "df -h",
                        "restart a service": "sv restart", "no sound": "wpctl", "wallpaper": "Desktop",
                        "find a file": "find ~", "my wifi is brokn": "nmtui", "is apparmor on": "apparmor"}.items():
            r = self.run_("help", *q.split()); self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(want, r.stdout.split("See also")[0], q)

    def test_unknown(self):
        self.assertEqual(self.run_("help", "zzzz").returncode, 1)
        self.assertNotIn("Traceback", self.run_("frobnicate").stderr)
        self.assertIn("Did you mean: karasu checkup", self.run_("chekup").stderr)
        self.assertIn("karasu setup", self.run_("capital", "of", "france").stdout)

    def test_ask_sends_notes_and_persona(self):
        self.conf(); r = self.run_("ask", "why is my wifi broken")
        self.assertIn("Try nmtui.", r.stdout)
        sys_ = SEEN[0]["messages"][0]["content"]
        self.assertIn("You are Karasu", sys_); self.assertIn("nmcli device", SEEN[0]["messages"][-1]["content"])

    def test_reply_cannot_control_terminal(self):
        self.conf(); Fake.reply = "a\x1b]0;pwn\x07b\x1b[2Jc\u202ed\r!"
        out = self.run_("ask", "hi").stdout
        for bad in "\x1b\x07\u202e\r": self.assertNotIn(bad, out)

    def test_public_address_refused(self):
        for u in ("http://8.8.8.8:80", "http://0.0.0.0:80", "file:///etc/passwd", "http://u:p@127.0.0.1:1"):
            self.conf(u); r = self.run_("ask", "secret"); self.assertEqual(r.returncode, 1, u)
        self.assertEqual(SEEN, [])

    def test_redirect_not_followed(self):
        self.conf(); Fake.reply = "redirect"
        self.assertIn("302", self.run_("ask", "hi").stderr)

    def test_bad_key_and_open_file(self):
        self.conf(key="wrong"); self.assertIn("refused the key", self.run_("status").stderr)
        self.conf(mode=0o644); self.assertIn("chmod 600", self.run_("status").stderr)

    def test_server_down(self):
        self.conf("http://127.0.0.1:1"); r = self.run_("ask", "hi")
        self.assertIn("can't reach", r.stdout); self.assertNotIn("Traceback", r.stderr)
        self.assertIn("nmtui", self.run_("wifi", "broken").stdout)

    def test_setup_protects_key(self):
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(sys.executable, [sys.executable, str(TOOL), "setup"], self.env)
        out = b""
        def upto(s):
            nonlocal out
            while s not in out: out += os.read(fd, 1024)
        upto(b"8080): "); os.write(fd, self.url.encode() + b"\n")
        upto(b"type): "); os.write(fd, b"k1\n"); upto(b"Connected")
        os.waitpid(pid, 0)
        f = Path(self.d.name, ".config/karasu/config.ini")
        self.assertEqual(f.stat().st_mode & 0o777, 0o600); self.assertIn("k1", f.read_text())
        self.assertNotIn(b"k1", out)

    def test_plain_question_needs_no_command(self):
        self.assertIn("nmtui", self.run_("my", "wifi", "is", "broken").stdout)

    def test_guesses_are_never_shown_as_facts(self):
        self.conf(); Fake.reply = "[happy] The forecast is clear, with a high of 65!"
        out = self.run_("should i worry about the weather on my trip").stdout; self.assertNotIn("65!", out.split("guess")[-1]); self.assertRegex(out, "guess|permission|Which town")
        Fake.reply = "[look up: crabs]"; out = self.run_("tell me of crabs").stdout; self.assertIn("permission", out); self.assertNotIn("[look", out)

    def test_memory(self):
        self.run_("remember", "likes dark roast"); self.run_("remember", "owns a ham radio")
        f = Path(self.d.name, ".config/karasu/memory.json")
        self.assertEqual(f.stat().st_mode & 0o777, 0o600)
        self.run_("forget", "1"); out = self.run_("memory").stdout
        self.assertNotIn("roast", out); self.assertIn("ham radio", out)
        self.assertEqual(self.run_("remember", "my password is x").returncode, 1)
        self.assertNotIn("password", f.read_text())
        self.conf(); self.run_("ask", "hi"); self.assertIn("ham radio", SEEN[0]["messages"][0]["content"])
        f.write_text("broken"); self.assertEqual(self.run_("memory").returncode, 0)

    def test_mood_reaches_ai(self):
        self.conf(); temps = []
        for m in ("quiet", "chaotic"):
            self.run_("mood", m); self.run_("ask", "hi"); temps.append(SEEN[-1]["temperature"])
            self.assertIn({'quiet': 'sleepy and brief', 'chaotic': 'strange side'}.get(m, 'mood right now'), SEEN[-1]["messages"][0]["content"])
        self.assertLess(*temps)

    def test_chat_keeps_the_thread(self):
        self.conf(); r = self.run_("chat", input="first\nsecond\nbye\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([m["content"].split("\n")[0] for m in SEEN[1]["messages"][1:]], ["first", "Try nmtui.", "second"])
        self.assertEqual(SEEN[0]["messages"][0], SEEN[1]["messages"][0])

    def test_feelings_are_hidden_and_openings_vary(self):
        self.conf(); Fake.reply = "[happy] Hello you two! [curious] What now?"; r = self.run_("chat", input="first\nsecond\nbye\n")
        self.assertIn("Hello you two! What now?", r.stdout); self.assertNotIn("[happy]", r.stdout)
        self.assertIn("You already started replies with: \"Hello you two! What\"", SEEN[1]["messages"][-1]["content"])

    def test_chat_offline(self):
        r = self.run_("chat", input="hello\nwifi\nxyzzy plugh\n"); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("nmtui", r.stdout)

    def test_kind_when_it_matters(self):
        for mood in ("quiet", "chaotic"):
            self.run_("mood", mood); self.assertRegex(self.run_("i", "feel", "really", "sad").stdout, "someone you trust|sounds like a lot|don't have to|Let's go slowly")

    def test_hidden_thinking_removed(self):
        self.conf(); Fake.reply = "<think>secret plan</think>Hello."
        out = self.run_("ask", "hi").stdout; self.assertNotIn("secret", out); self.assertIn("Hello.", out)

    def test_planning_never_shown(self):
        self.conf()
        for r in ("Thinking Process:\n\n1. **Analyze** secret", "**Thinking Process:** secret", "<|channel>thought secret<channel|>Hello there."):
            Fake.reply = r; got = self.run_("ask", "hi"); self.assertNotIn("secret", got.stdout + got.stderr, r)
        self.assertIn("Hello there.", got.stdout)

    def test_long_reply_whole_and_plain(self):
        self.conf(); Fake.reply = "Mm. **Fine.** 2 * 3 is 6, *obviously*.\n" + "word " * 300 + "end *"
        self.assertIn(Fake.reply.replace("**", ""), self.run_("ask", "hi").stdout)

    def test_checkup(self):
        r = self.run_("checkup"); self.assertEqual(r.returncode, 0, r.stderr); self.assertIn("Memory:", r.stdout)

    def test_never_runs_commands(self):
        src = TOOL.read_text()
        for bad in ("subprocess", "os.system", "popen", "eval(", "os.exec", "pty"): self.assertNotIn(bad, src)

    def test_ai_out_of_memory_is_explained(self):
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"])); self.send_response(200); self.end_headers()
                self.wfile.write(b'data: {"error":{"code":500,"message":"decode() failed: vk::Device::allocateMemory: ErrorOutOfDeviceMemory","type":"server_error"}}\n\n')
        s = http.server.HTTPServer(("127.0.0.1", 0), H); __import__("threading").Thread(target=s.serve_forever, daemon=True).start()
        c = Path(self.env["HOME"]) / ".config/karasu"; c.mkdir(parents=True, exist_ok=True); f = c / "config.ini"
        f.write_text(f"[server]\nurl=http://127.0.0.1:{s.server_port}\nkey=x\nmodel=m\n"); f.chmod(0o600)
        r = self.run_("ask", "tell", "me", "about", "trains"); s.shutdown()
        self.assertIn("ran out of memory", r.stdout + r.stderr)

    def test_lessons(self):
        out = self.run_("learn").stdout; self.assertIn("3-nmap", out)
        for which in ("3", "nmap", "3-nmap"): self.assertIn("nmap 127.0.0.1", self.run_("learn", which).stdout)
        self.assertNotEqual(self.run_("learn", "zzz").returncode, 0)
        for f in (ROOT / "overlay/usr/share/karasuos/lessons").glob("*.md"):
            text = f.read_text(); self.assertIn("written permission", text, f); self.assertLess(max(map(len, text.split("\n"))), 98, f)

    def test_right_page_first(self):
        for q, want in (("my wifi is brokn", "Wi-Fi"), ("teach me nmap", "Lesson 3"), ("what is sql injection", "Lesson 8"), ("take a screenshot", "Screenshot")):
            self.assertIn(want, self.run_("ask", *q.split()).stdout.split("\n")[0], q)

    def test_hello(self): self.assertIn("Karasu:", self.run_("hello").stdout)

    def test_desktop_only_starts_fixed_programs(self):
        src = (ROOT / "overlay/usr/bin/karasu-desktop").read_text()
        self.assertEqual(src.count("subprocess."), src.count("subprocess.DEVNULL") + 1)
        for call in re.findall(r"(?<!def )(?<![.\w])start\((.*?)\)", src):
            self.assertTrue(call.startswith(("[\"", "brain.LAUNCH[action]")), call)
        for bad in ("os.system", "eval(", "os.exec", "shell=True"): self.assertNotIn(bad, src)
