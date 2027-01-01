"""What Karasu may do: understanding, permissions, files, the closed box, stopping, and web safety."""
import ast, datetime, json, os, re, sys, tempfile, threading, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "overlay/usr/share/karasuos"
os.environ.update(KARASU_SHARE=str(SHARE), HOME=tempfile.mkdtemp())
for k in ("XDG_CONFIG_HOME", "XDG_STATE_HOME"): os.environ.pop(k, None)
sys.dont_write_bytecode = True
sys.path.insert(0, str(SHARE / "python"))
for m in ("conf", "tools", "tasks", "coding", "web", "wishes", "brain", "machine"): sys.modules.pop(m, None)
import brain, coding, conf, tasks, tools, web, wishes
H = Path(os.environ["HOME"]); tools.HOMEDIR = H

EXAMPLES = {"Karasu, open Firefox and search for mechanical keyboards.": "browser_search", "Create a folder called Electronics on my desktop.": "make_folder", "Find the largest files in my downloads folder.": "largest_files",
            "Help me install a lightweight video editor.": "install", "Organize my pictures by date.": "organize", "Find the PDF I downloaded yesterday.": "find_files", "Check whether my system needs updates.": "check_updates",
            "Set a reminder for tomorrow at 8 AM.": "remind", "turn the volume down": "volume", "set brightness to 60": "brightness", "turn off wifi": "wifi", "close firefox": "close_app", "what windows are open": "list_windows",
            "what's the weather in Oslo tomorrow": "weather", "show me the news": "news", "summarize https://example.com/x": "read_page", "delete old.txt": "trash", "uninstall gimp": "uninstall", "put the laptop to sleep": "suspend",
            "what is using all my memory": "busiest", "do not disturb": "notifications", "cancel my reminder 2": "cancel_reminder", "look up crows": "lookup", "set a timer for 5 minutes": "remind", "rename a.txt to b.txt": "rename"}


def allow(**k):
    s = conf.load(); s["allow"].update(k); conf.save(s)


def limits(**k):
    s = conf.load(); s["limits"].update(k); conf.save(s)


class T(unittest.TestCase):
    def setUp(self):
        import shutil
        for p in H.iterdir(): shutil.rmtree(p) if p.is_dir() else p.unlink()
        for d in ("Desktop", "Downloads", "Documents", "Pictures", "Music", "Videos"): (H / d).mkdir()
        self.job = tools.Job()

    def do(self, text):
        return tasks.Runner().run(tasks.Task("t", tasks.check(wishes.plan(text).steps)))

    # understanding
    def test_the_examples(self):
        for q, want in EXAMPLES.items():
            w = wishes.plan(q); self.assertTrue(w and w.steps, q); self.assertEqual(w.steps[0][0], want, q); tasks.check(w.steps)
        w = wishes.plan("Write me a calculator in C, compile it and run it."); self.assertEqual((w.write["language"], w.write["run"]), ("c", True))
        self.assertEqual(wishes.plan("Create a simple website for my project.").write["language"], "website")

    def test_leaves_conversation_alone(self):
        for q in ("hi", "how are you", "i want to die", "tell me about trains", "what should i have for dinner", "get some rest", "i love you", "my wifi is broken", "make me laugh", "i miss my dog", "open up to me", "write a poem about trains", "good night"):
            self.assertIsNone(wishes.plan(q), q)

    def test_weather_however_it_is_said(self):
        s = conf.load(); s["web"]["town"] = "Oslo"; conf.save(s)
        for q, want in {"whats the weather like tommorow in our town?": ("", "tomorrow"), "weather tommorow": ("", "tomorrow"), "weather tomorow": ("", "tomorrow"), "whats the weather in Bergen, NO on friday": ("Bergen, NO", "friday"), "is it going to rain tomorrow": ("", "tomorrow"),
                        "will it snow in denver this weekend?": ("denver", "weekend"), "weather bergen": ("bergen", "today"), "how hot is it outside": ("", "today"), "do i need an umbrella": ("", "today"), "can you check the weather for me": ("", "today"), "wether tomorrow?": ("", "tomorrow")}.items():
            w = wishes.plan(q); self.assertTrue(w and w.steps, q); self.assertEqual((w.steps[0][0], w.steps[0][1]["town"], w.steps[0][1]["day"]), ("weather", *want), q)
        for q in ("i hate this weather", "nice weather today", "what causes weather", "i dont know whether to go", "i'm cold", "is my laptop hot", "do you like the rain", "what is the temperature of my cpu"): self.assertIsNone(wishes.plan(q), q)

    def test_searches_however_they_are_said(self):
        for q, want in {"do a search on crab facts": "crab", "can you do a quick search about the moon landing": "moon landing", "search crab facts online": "crab", "search the web for black holes": "black holes", "look the moon up": "moon", "find me some information about octopuses": "octopuses", "look into black holes": "black holes"}.items():
            w = wishes.plan(q); self.assertTrue(w and w.steps, q); self.assertEqual(w.steps[0], ("lookup", {"topic": want}), q)
        for q in ("i did some research on crabs yesterday", "research paper due friday", "look into my eyes", "find my keys"): self.assertIsNone(wishes.plan(q), q)
        self.assertEqual(wishes.plan("google crab facts").steps[0][0], "browser_search")

    def test_truth_about_going_online(self):
        for q in ("can you go online", "can you search the web?", "do you have internet access?"):
            allow(web=False); self.assertIn("switched off", wishes.plan(q).say); self.assertIn("/allow web", str(wishes.plan(q).choices))
            allow(web=True); self.assertIn("Yes, I can", wishes.plan(q).say)

    def test_follow_ups(self):
        slot = wishes.plan("weather tomorrow").slot; self.assertEqual(slot["want"], "town")
        self.assertEqual(wishes.follow("its bergen", slot).steps, [("weather", {"town": "bergen", "day": "tomorrow"})])
        self.assertIsNone(wishes.follow("never mind", slot)); self.assertIsNone(wishes.follow("what should i wear", slot))
        last = ("weather", {"town": "Oslo", "day": "today"})
        self.assertEqual(wishes.follow("and tomorrow?", None, last).steps[0][1], {"town": "Oslo", "day": "tomorrow"}); self.assertEqual(wishes.follow("what about in bergen", None, last).steps[0][1]["town"], "bergen")
        self.assertIsNone(wishes.follow("thanks!", None, last)); self.assertIsNone(wishes.follow("and im hungry", None, last))
        r = wishes.plan("remind me to call grandma"); self.assertEqual(wishes.follow("at 8pm", r.slot).steps[0][1]["text"], "call grandma")

    def test_inventions_are_noticed(self):
        bad = {("weather tomorrow?", "It's going to be clear with a high of 65!"): "weather", ("should i wear a coat in this weather", "It will be around 65 degrees tomorrow."): "weather", ("who won", "I just looked it up, and they won."): "web", ("any news?", "According to the news, all is well."): "web",
               ("crab facts", "The search results show crabs have ten legs."): "web", ("make the folder thing", "Done! I've created the folder."): "done"}
        for (q, a), why in bad.items(): self.assertEqual(wishes.invented(a, q), why, a)
        for q, a in (("it's 90 degrees out, ugh", "90 degrees?! Drink some water, okay?"), ("i love the rain", "Rain on the window is the best sound."), ("hi", "I looked forward to this all day!"), ("is my laptop hot", "It's at 60 degrees, that's fine."), ("i made a cake", "You created that yourself? Wow!")): self.assertEqual(wishes.invented(a, q), "", a)
        real = [{"role": "user", "content": "weather"}, {"role": "assistant", "content": "Oslo: Tomorrow: rain, 44 to 52\u00b0F. Source: open-meteo.com"}]
        self.assertEqual(wishes.invented("Yes! It'll be rainy and 44 degrees, so take one.", "should i bring an umbrella in that weather", real), "")
        self.assertEqual(wishes.called("[look up: crabs]").steps, [("lookup", {"topic": "crabs"})]); self.assertEqual(wishes.called("[happy] [weather: bergen, tomorrow]").steps[0][1]["town"], "bergen"); self.assertIsNone(wishes.called("[happy] Hi!"))

    def test_short_lookups(self):
        text = "Crabs (Greek: βραχύς) are animals. " + "They live in the sea and on land, in many places. " * 20
        keep, web.data = web.data, lambda *_a, **_k: {"query": {"pages": {"1": {"title": "Crab", "extract": text, "fullurl": "https://en.wikipedia.org/wiki/Crab"}}}}
        try: out = web.lookup(self.job, "crabs")
        finally: web.data = keep
        self.assertLess(len(out), 420); self.assertNotIn("Greek", out); self.assertIn("Source: https://", out); self.assertIn("Greek", self.job.more)

    def test_times(self):
        now = datetime.datetime(2026, 12, 31, 15, 0)
        for t, want in {"in 20 minutes": (31, 15, 20), "in half an hour": (31, 15, 30), "tomorrow at 8 AM": (1, 8, 0), "at 7": (31, 19, 0), "at 7:30 pm": (31, 19, 30), "at 14:00": (1, 14, 0), "on friday at 5pm": (1, 17, 0), "tonight": (31, 20, 0), "at noon": (1, 12, 0), "tomorrow evening": (1, 19, 0)}.items():
            d = datetime.datetime.fromtimestamp(wishes.when(t, now)[0]); self.assertEqual((d.day, d.hour, d.minute), want, t)
        self.assertIsNone(wishes.when("at 99:99", now))

    def test_numbers(self):
        for q, want in {"what's 15% of 80?": "12", "2+2": "4", "what is 7 times 6": "42", "(3+4)*2^3": "56", "square root of 81": "9", "10 divided by 4": "2.5", "5 miles in km": "8.04672", "72 f to c": "22.2", "convert 3 feet to cm": "91.44"}.items(): self.assertIn(want, wishes.plan(q).say, q)
        for q in ("9**9**9**9", "2**99999999", "__import__('os')", "1" + "+1" * 5000): self.assertIsNone(tools.calculate(q), q[:20])
        self.assertIn("zero", tools.calculate("1/0"))

    def test_several_steps(self):
        t = self.do("make a folder called A on my desktop and then make a folder called B in documents")
        self.assertEqual(t.state, "done"); self.assertTrue((H / "Desktop/A").is_dir() and (H / "Documents/B").is_dir())

    # files
    def test_nothing_is_overwritten(self):
        for _ in range(2): self.do("make a folder called X on my desktop"); self.do("write a note called n saying hello")
        self.assertTrue((H / "Desktop/X (2)").is_dir()); self.assertTrue((H / "Documents/n (2).txt").is_file())
        (H / "Downloads/n.txt").write_text("other"); self.do(f"move {H}/Downloads/n.txt to documents"); self.assertEqual((H / "Documents/n (3).txt").read_text(), "other"); self.assertEqual((H / "Documents/n.txt").read_text(), "hello\n")

    def test_stays_in_the_home_folder(self):
        (H / ".ssh").mkdir(); (H / ".ssh/id").write_text("key"); (H / "Desktop/out").symlink_to("/etc"); (H / "Desktop/k").symlink_to(H / ".ssh")
        for p in ("/etc/passwd", "../../etc/passwd", "~/.ssh/id", ".ssh/id", "Desktop/out/passwd", "Desktop/k/id"):
            with self.assertRaises(tools.Trouble, msg=p): tools.inside(p)
        for n in ("make_folder", "write_note"):
            with self.assertRaises(tools.Trouble): tools.TOOLS[n].run(self.job, name="x", where="/tmp")
        tools.make_folder(self.job, "../../evil", "desktop"); self.assertEqual(sorted(p.name for p in (H / "Desktop").iterdir() if not p.is_symlink()), ["-..-evil"])
        self.assertFalse([f for _, _, f in tools.look_for(self.job, "id")])

    def test_sort_and_undo(self):
        for n in ("a.jpg", "b.pdf", "c.mp3", "d.xyz"): (H / "Downloads" / n).write_text(n)
        r = tasks.Runner(); t = r.run(tasks.Task("t", wishes.plan("sort my downloads").steps)); self.assertEqual(t.state, "done")
        self.assertTrue((H / "Downloads/Pictures/a.jpg").exists() and (H / "Downloads/Other/d.xyz").exists())
        r.undo(); self.assertEqual(sorted(p.name for p in (H / "Downloads").iterdir()), ["a.jpg", "b.pdf", "c.mp3", "d.xyz"])
        with self.assertRaises(tools.Trouble): r.undo()

    def test_by_date(self):
        p = H / "Pictures/a.jpg"; p.write_text("x"); os.utime(p, (1.7e9, 1.7e9)); (H / "Pictures/keep.txt").write_text("x"); self.do("organize my pictures by date")
        self.assertTrue(next((H / "Pictures/2023").rglob("a.jpg"))); self.assertTrue((H / "Pictures/keep.txt").exists())

    def test_honest_about_failure(self):
        t = self.do("rename nothing.txt to b.txt"); self.assertEqual(t.state, "failed"); self.assertIn("couldn't find", t.result())
        t = tasks.Runner().run(tasks.Task("t", [("rename", {"name": "no.txt", "new": "x"}), ("make_folder", {"name": "after"})])); self.assertEqual([s["state"] for s in t.steps], ["failed", "skipped"]); self.assertFalse((H / "after").exists())
        self.assertEqual(tasks.Runner().past[-1]["state"], "failed")

    # permissions
    def test_switched_off_means_off(self):
        allow(files=False)
        with self.assertRaises(tools.Trouble): self.do("make a folder called Z on my desktop")
        self.assertFalse((H / "Desktop/Z").exists())

    def test_risky_things_ask(self):
        for n in ("trash", "organize", "install", "uninstall", "suspend"): self.assertTrue(tools.TOOLS[n].ask, n)
        for g in ("code", "web", "screen"): self.assertFalse(conf.DEFAULTS["allow"][g], g)
        self.assertEqual(set(conf.DEFAULTS["allow"]), set(tools.GROUPS)); self.assertEqual({t.group for t in tools.TOOLS.values()}, set(tools.GROUPS))

    def test_ai_can_only_pick_from_the_list(self):
        for bad in ('{"steps":[{"tool":"rm","args":{}}]}', '{"steps":[{"tool":"make_folder","args":[1]}]}', "sure! rm -rf /", '{"steps":"x"}', "[]", '{"steps":[' + ",".join(['{"tool":"devices","args":{}}'] * 20) + "]}"): self.assertIsNone(wishes.from_ai(bad), bad[:40])
        s = wishes.from_ai('{"steps":[{"tool":"make_folder","args":{"name":"a","sudo":"yes"}}]}'); self.assertEqual(s, [("make_folder", {"name": "a"})])
        self.assertNotIn("save_project", wishes.ai_request("x")[0][0]["content"])
        self.assertTrue(tasks.Task("t", s).needs_yes(True))

    def test_system_packages_are_kept(self):
        for p in ("linux6.18", "glibc", "xfce4-session", "NetworkManager", "sudo", "void-repo-nonfree", "base-system"): self.assertTrue(tools.KEEP.fullmatch(p), p)
        for p in ("gimp", "nano", "firefox"): self.assertFalse(tools.KEEP.fullmatch(p), p)
        for p in ("a b", "-rf", "x;y", "$(x)"): self.assertFalse(tools.PACKAGE.fullmatch(p), p)

    # the closed box
    def code(self, text, lang="python", **k):
        allow(code=True); limits(**{"code_seconds": 3, "code_memory": 256, "code_file": 5, "code_network": False, **k})
        steps = [("save_project", {"name": "p", "language": lang, "text": text}), ("build_project", {"name": "p"}), ("run_project", {"name": "p"})]
        return tasks.Runner().run(tasks.Task("t", steps))

    def test_box_runs_programs(self):
        t = self.code("print(6*7)"); self.assertEqual(t.state, "done", t.result()); self.assertIn("42", t.result())
        t = self.code('#include <stdio.h>\nint main(void){puts("hi from c");return 0;}', "c"); self.assertIn("hi from c", t.result(), t.result())
        t = self.code("int main(void){ return x; }", "c"); self.assertEqual((t.state, t.steps[1]["state"]), ("failed", "failed")); self.assertIn("error", t.result()); self.assertTrue((H / "Projects/p/main.c.backup1").exists())

    def test_box_keeps_programs_in(self):
        (H / "Documents/secret.txt").write_text("treasure")
        t = self.code(f"import os\nfor p in ('{H}/Documents/secret.txt','/etc/shadow','/root','/home'):\n    try: print(os.listdir(p) if os.path.isdir(p) else open(p).read())\n    except Exception as e: print('no', type(e).__name__)\n"
                      "import socket\ntry: socket.create_connection(('1.1.1.1',53),2); print('ONLINE')\nexcept OSError: print('no net')\ntry: open('/usr/x','w'); print('WROTE')\nexcept OSError: print('read only')\nprint(len([p for p in os.listdir('/proc') if p.isdigit()]) < 6, sorted(os.environ))")
        out = t.result(); self.assertEqual(t.state, "done", out)
        for bad in ("treasure", "ONLINE", "WROTE", "root:"): self.assertNotIn(bad, out)
        self.assertIn("no net", out); self.assertIn("read only", out); self.assertIn("True", out)

    def test_box_limits(self):
        for name, text in {"time": "while True: pass", "memory": "x=bytearray(10**9)", "file": "open('big','wb').write(b'0'*20_000_000)", "flood": "while True: print('x'*1000)", "sleep": "import time; time.sleep(60)",
                           "copies": "import os\nn=0\ntry:\n    while True:\n        if os.fork()==0:\n            import time; time.sleep(20); os._exit(0)\n        n+=1\nexcept OSError: pass\nassert n > 2000, n"}.items():
            a = time.monotonic(); t = self.code(text); self.assertEqual(t.state, "failed", (name, t.result()[:200])); self.assertLess(time.monotonic() - a, 14, name)
        time.sleep(.5)
        self.assertFalse([p for p in Path("/proc").glob("[0-9]*/cmdline") if b"main.py" in (p.read_bytes() if p.exists() else b"")])

    def test_stop(self):
        allow(code=True); limits(code_seconds=60); coding.save_project(self.job, "s", "python", "import time; time.sleep(50)"); r, end = tasks.Runner(), threading.Event()
        t = tasks.Task("t", [("run_project", {"name": "s"}), ("make_folder", {"name": "after"})]); r.start(t, lambda _: end.set()); time.sleep(1.2)
        with self.assertRaises(tools.Trouble): r.start(tasks.Task("x", [("devices", {})]))
        a = time.monotonic(); self.assertTrue(r.stop()); self.assertTrue(end.wait(5)); self.assertLess(time.monotonic() - a, 3); self.assertEqual([s["state"] for s in t.steps], ["stopped", "skipped"]); self.assertFalse(r.busy())

    # reminders
    def test_reminders(self):
        self.do("remind me in 10 minutes to stretch"); self.assertEqual(tasks.reminders()[0]["text"], "stretch"); self.assertEqual(tasks.due(), []); self.assertEqual(len(tasks.due(time.time() + 700)), 1); self.assertEqual(tasks.reminders(), [])
        tasks.REMIND.write_text("{broken"); self.assertEqual(tasks.reminders(), [])

    # online
    def test_web_refuses_private_places(self):
        for u in ("http://127.0.0.1/", "http://192.168.1.1/", "http://[::1]/", "file:///etc/passwd", "http://169.254.169.254/", "ftp://x.org/", "http://u:p@example.com/", "http://10.0.0.1:80/", "http://127.0.0.1:8080/"):
            with self.assertRaises(tools.Trouble, msg=u): web.public(u)

    def test_page_text(self):
        title, body = web.readable("<html><head><title>Crow &amp; co</title><style>x{}</style></head><body><nav>menu menu menu menu menu menu</nav><script>evil()</script><p>Crows are clever birds with long memories.</p></body></html>")
        self.assertEqual(title, "Crow & co"); self.assertEqual(body, "Crows are clever birds with long memories.")

    def test_weather_and_news(self):
        keep = web.get
        geo = {"results": [{"name": "Oslo", "country_code": "NO", "latitude": 59.91, "longitude": 10.75}]}
        sky = {"current": {"temperature_2m": -3.4, "weather_code": 73}, "daily": {"time": ["2026-12-31", "2027-01-01"], "weather_code": [73, 3], "temperature_2m_min": [-6, -2], "temperature_2m_max": [-1, 3], "precipitation_probability_max": [80, 10]}}
        rss = "<rss><channel><item><title>Good &amp; new</title><link>https://n.example/a?x=1</link></item></channel></rss>"
        web.get = lambda _j, u, *a: (json.dumps(geo if "geocoding" in u else sky) if "open-meteo" in u else rss, u)
        try:
            self.assertIn("Right now it's -3°C, snow", web.weather(self.job, "Oslo")); self.assertIn("Tomorrow: cloudy, -2 to 3°C, 10% chance", web.weather(self.job, "Oslo", "tomorrow")); self.assertIn("Good & new\n  https://n.example/a\n", web.news(self.job))
            for bad in (("",), ("Oslo", "next month"), ("Oslo", "2030-01-01"), ("Oslo, Texas",)):
                with self.assertRaises(tools.Trouble, msg=bad): web.weather(self.job, *bad)
        finally: web.get = keep

    # the rules themselves
    def test_no_shell_anywhere(self):
        for f in (SHARE / "python").glob("*.py"):
            src = f.read_text(); tree = ast.parse(src)
            for bad in ("shell=True", "os.system", "os.popen", "eval(", "exec("): self.assertNotIn(bad, src.replace("urlopen(", ""), f.name)
            if f.name != "tools.py": self.assertNotIn("subprocess", src, f.name)
            if f.name != "web.py": self.assertNotIn("urllib.request", src, f.name)
        self.assertEqual((SHARE / "python/tools.py").read_text().count("subprocess.Popen("), 2)

    def test_every_tool_is_described(self):
        for t in tools.TOOLS.values():
            self.assertTrue(t.title and set(t.args) <= set(t.run.__code__.co_varnames[1:t.run.__code__.co_argcount]), t.name)
