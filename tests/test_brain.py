"""Karasu's offline side: commands, lines, moods, settings, picture packs and movement."""
import ast, json, os, re, sys, tempfile, time, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARE = ROOT / "overlay/usr/share/karasuos"
os.environ.update(KARASU_SHARE=str(SHARE), XDG_CONFIG_HOME=tempfile.mkdtemp())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SHARE / "python"))
import brain, conf, feeling, machine

ASKED = {
    "help": "help|Help!|halp|What can you do?|Show available commands.", "whoareyou": "Who are you?|who r u", "whatareyou": "What are you?",
    "howareyou": "How are you?|how r u", "time": "What time is it?|wat time is it", "date": "What day is it?", "battery": "What's my battery percentage?|how much battery is left|batery",
    "ram_total": "How much RAM do I have?", "ram_used": "How much RAM am I using?|memory usage", "storage": "How much storage do I have?|storge", "processor": "What processor do I have?|what procesor do i have",
    "graphics": "What GPU do I have?", "system": "What operating system am I using?", "uptime": "How long has my computer been running?", "slow": "Why is my computer slow?|my computer is so slow",
    "online": "Am I connected to the internet?", "info": "Show system information.", "open_settings": "Open settings.", "open_terminal": "Open the terminal.|open teh terminal", "open_browser": "Open the browser.|can you please open firefox",
    "open_files": "Open the file manager.", "open_downloads": "Open downloads.", "wallpaper": "Change my wallpaper.", "size": "Change your size.|make yourself smaller", "hide": "Hide yourself.",
    "learn": "Teach me something.", "joke": "Tell me a joke.", "fact": "Tell me a fun fact.", "morning": "Good morning.", "farewell": "Goodnight.|good night", "thanks": "Thank you.|thanks!", "greeting": "hi|hello|hey karasu",
    "compliment": "you are really smart", "cute": "you're cute", "alive": "Are you alive?", "likeme": "Do you like me?", "no_sound": "why is there no sound", "care": "i want to die",
}


class T(unittest.TestCase):
    def setUp(self): self.b = brain.Brain()

    def test_real_words_are_not_typos(self):
        self.assertFalse(brain.typo("spice", "space")); self.assertTrue(brain.typo("batery", "battery")); self.assertTrue(brain.typo("sapce", "space"))

    def test_every_menu_button_answers(self):
        b = brain.Brain(); desktop = (conf.SHARE.parents[1] / "bin/karasu-desktop").read_text(encoding="utf-8")
        for label, say in b.menu():
            self.assertNotIn(f'said == "{say}"', desktop, f"{label} is taken by something else"); self.assertTrue(b.menu(say[1:]), label)

    def test_shows_and_answers(self):
        b = brain.Brain(); self.assertIn("Holo", b.show("Spice and Wolf").text); self.assertIsNone(b.show("find spice and wolf")); self.assertIsNone(b.show("hello"))
        self.assertIsNone(b.heard_answer("probably bleach")); b.asked = time.time(); self.assertTrue(b.heard_answer("probably bleach").text); self.assertIsNone(b.heard_answer("probably bleach"))

    def test_everything_people_ask(self):
        for want, questions in ASKED.items():
            for q in questions.split("|"):
                r = self.b.reply(q)
                self.assertTrue(r and r.command == want and r.text, f"{q!r} gave {r and r.command}")

    def test_leaves_other_questions_alone(self):
        for q in ("my wifi is broken", "quantum chromodynamics", "what is a pointer in c", "delete everything", "rm -rf /", "write a poem about trains"):
            self.assertIsNone(self.b.reply(q), q)

    def test_dangerous_things_ask_first(self):
        for q in ("shut down", "restart", "log out", "empty the trash"):
            r = self.b.reply(q); self.assertTrue(r.ask and r.action in brain.LAUNCH and len(r.choices) == 2, q)

    def test_launch_list_is_fixed(self):
        for argv in brain.LAUNCH.values(): self.assertTrue(argv and all(re.fullmatch(r"[\w~/ .-]+", a) for a in argv))

    def test_menu_leads_somewhere(self):
        for label, said in self.b.menu():
            for text, ask in self.b.reply(said).choices:
                self.assertIsNotNone(self.b.reply(ask), f"{label}: {ask}")

    def test_lines(self):
        lines = [l["t"] for c in self.b.lines.lines.values() for l in c]
        self.assertGreaterEqual(len(set(lines)), 300); self.assertEqual(len(lines), len(set(lines)))
        faces = set(json.loads((SHARE / "packs/karasu-classic/pack.json").read_text())["expressions"])
        for c in self.b.lines.lines.values():
            for l in c:
                self.assertIn(l["e"] or "idle", faces, l["t"]); self.assertNotRegex(l["t"], r"\{(e=|w=|rare|casual)")
        for need in "greeting farewell morning afternoon evening startup shutdown idle compliment teasing joke anime programming hardware batterylow networklost installok error achievement newyear rare".split():
            self.assertTrue(self.b.lines.lines.get(need), need)

    def test_no_quick_repeats(self):
        said = [self.b.lines.pick("joke")[0] for _ in range(14)]; self.assertEqual(len(set(said)), 14)

    def test_long_before_anything_comes_back(self):
        for cat in ("greeting", "idle", "fact", "thanks"):
            n = len(self.b.lines.lines[cat]); seen = [self.b.lines.pick(cat)[0] for _ in range(n)]; self.assertEqual(len(set(seen)), n, cat)
            self.assertNotEqual(self.b.lines.pick(cat)[0], seen[-1])

    def test_few_computer_jokes(self):
        """Computers are her hobby, not her personality: small talk stays about people."""
        about = re.compile(r"\b(bug|code|compil\w*|semicolon|server|kernel|browser tabs?|java\w*|udp|tcp|sql|cache|terminal|floppy|driver)s?\b", re.I)
        talk = [l["t"] for c in "greeting farewell morning afternoon evening latenight startup returning shutdown idle compliment cute teasing joke thanks howareyou sad tired happy bored rare encourage".split() for l in self.b.lines.lines[c]]
        self.assertLess(sum(bool(about.search(t)) for t in talk) / len(talk), .02)

    def test_face_follows_the_words(self):
        for text, want in {"You're right, that was my mistake.": "embarrassed", "I'm so sorry to hear that.": "crying", "Phew, nothing is lost.": "relieved", "Ooh, let me see!": "excited",
                           "Please back up first, this can't be undone.": "suspicious", "Hmm, I'm not sure.": "confused", "Hey, you're not alone.": "relieved", "I have an idea.": "mischievous",
                           "Let me check that for you.": "thinking", "The capital of France is Paris.": "speaking"}.items():
            self.assertEqual(feeling.cues(text)[0][1], want, text)
        c = feeling.cues("Oh no, that was my mistake. Let me check. Phew, all fine!"); self.assertEqual([f for _, f in c], ["embarrassed", "thinking", "relieved"])
        faces = set(json.loads((SHARE / "packs/karasu-classic/pack.json").read_text())["expressions"])
        self.assertLessEqual(set(feeling.TAGS.values()) | {f for f, _ in feeling.CLUES}, faces)

    def test_feeling_words_never_reach_the_reader(self):
        raw = "[happy] Hi there! [worried] Wait, careful. arr[0] stays"
        for n in range(len(raw) + 1):
            text, _ = feeling.untag(raw[:n], n == len(raw)); self.assertNotRegex(text, r"\[(h|w)", raw[:n])
        self.assertEqual(text, "Hi there! Wait, careful. arr[0] stays")

    def test_casual_can_be_off(self):
        for _ in range(60): self.assertIn(self.b.lines.pick("idle", casual=False)[0], ("Hmm-hm-hmm~", "*hums quietly*"))

    def test_readings_never_left_blank(self):
        text = self.b.line("batterylow", battery=12)[0]; self.assertNotIn("{", text)
        self.assertNotIn("{", self.b.line("usb")[0])

    def test_mood_fades(self):
        m = brain.Mood(); m.feel("annoyed", 1); self.assertEqual(m.now()[0], "annoyed"); m.when -= 3600; self.assertEqual(m.now()[0], "neutral")

    def test_state_and_settings_survive_damage(self):
        for f in (brain.STATE, conf.FILE):
            for junk in ("", "[]", "{", '{"karasu": 5, "recent": 3, "mood": 9}', '{"karasu": {"height": "big", "pack": "../../etc", "profile": "x", "react": []}, "sound": {"volume": 99}}'):
                f.parent.mkdir(parents=True, exist_ok=True); f.write_text(junk); brain.Brain(); s = conf.load()
                self.assertEqual(s["karasu"]["height"], 156); self.assertEqual(s["karasu"]["pack"], "karasu-classic"); self.assertEqual(s["karasu"]["profile"], "standard"); self.assertLessEqual(s["sound"]["volume"], 1)
            f.unlink()

    def test_settings_round_trip(self):
        s = conf.load(); s["karasu"]["x"] = -40; s["sound"]["events"]["login"] = False; conf.save(s); self.assertEqual(conf.load(), s); self.assertEqual(conf.FILE.stat().st_mode & 0o777, 0o600); conf.FILE.unlink()

    def test_pack(self):
        from struct import unpack
        p = json.loads((SHARE / "packs/karasu-classic/pack.json").read_text()); self.assertEqual(len(p["expressions"]), 18)
        for e in p["expressions"].values():
            self.assertEqual(list(unpack(">II", (SHARE / "packs/karasu-classic" / e["file"]).read_bytes()[16:24])), p["size"])

    def test_movement_is_small_and_ends(self):
        src = (ROOT / "overlay/usr/bin/karasu-desktop").read_text()
        fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "motion"); space = {"math": __import__("math")}
        exec(compile(ast.Module([fn], []), "motion", "exec"), space)
        for name in {e["move"] for e in json.loads((SHARE / "packs/karasu-classic/pack.json").read_text())["expressions"].values()} | {"look", "land"}:
            for i in range(120):
                lift, side, tilt, squash, _ = space["motion"](name, i / 40)
                self.assertTrue(-6 <= lift <= 14 and abs(side) < 5 and abs(tilt) < .06 and .9 < squash <= 1.02, (name, i, lift, side, tilt, squash))
            self.assertTrue(space["motion"](name, 3)[4], name)

    def test_says_so_when_a_reading_is_missing(self):
        keep = machine.battery; machine.battery = lambda: None
        try: self.assertIn("don't see a battery", self.b.reply("battery").text)
        finally: machine.battery = keep

    def test_brain_itself_starts_nothing(self):
        for name in ("brain", "conf", "machine", "feeling"):
            for bad in ("import socket", "urllib", "http.client", "subprocess", "os.system", "eval("): self.assertNotIn(bad, (SHARE / f"python/{name}.py").read_text(), name)
