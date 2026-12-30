# Lesson 8: SQL injection, and how to stop it (sqlmap)
Only use this on your own machines, coursework, or systems you have written permission to test.

The bug: a program glues what you type into a database command, so your text
becomes part of the command. See it in Python:
  python3 - <<'PY'
import sqlite3
db = sqlite3.connect(":memory:")
db.execute("create table u(name, secret)")
db.execute("insert into u values('sakura','shiny')")
typed = "x' or '1'='1"
print("glued:", db.execute("select * from u where name='" + typed + "'").fetchall())
print("safe: ", db.execute("select * from u where name=?", (typed,)).fetchall())
PY

"glued" leaks everything. "safe" finds nothing, because the ? keeps data as
data. That one character is the fix, in every language.

sqlmap automates finding this bug. Point it only at a practice app in your
own lab, and read its --help first. It can change data.
