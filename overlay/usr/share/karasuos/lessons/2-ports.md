# Lesson 2: See what is listening (ss and netcat)
Only use this on your own machines, coursework, or systems you have written permission to test.

A port is a numbered door. A program that is "listening" has opened one.
  sudo ss -tulpn                 every open door on this laptop, and who holds it

Make one yourself. In terminal A, listen; in terminal B, connect:
  nc -l 127.0.0.1 4444
  nc 127.0.0.1 4444
Type in either one. That is a raw network connection with nothing on top.

While it is open, run ss again and find port 4444.

Defender's view: any line in ss that you can't explain is worth looking up.
