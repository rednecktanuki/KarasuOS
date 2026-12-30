# Write and run code: C, Python and the editor
Open Geany from the menu for a small editor with a Build button (F9, then F5).

  gcc -Wall -Wextra -g hello.c -o hello && ./hello
  gdb ./hello                find out why it crashed (run, then bt)
  python3 script.py
  python3 -m venv ~/env && . ~/env/bin/activate     a place for pip packages
  git init                   start keeping history

Always compile with -Wall. The compiler is trying to help you.
