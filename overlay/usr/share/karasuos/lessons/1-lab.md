# Lesson 1: Build a safe place to practice
Only use this on your own machines, coursework, or systems you have written permission to test.

Your lab can be this laptop. Start a tiny web server in one terminal:
  mkdir -p ~/lab && cd ~/lab && echo "hello karasu" > index.html
  python3 -m http.server 8000 --bind 127.0.0.1

Then visit http://127.0.0.1:8000 in Firefox. 127.0.0.1 always means "this
machine", so nothing leaves the laptop. Stop the server with Ctrl+C.

Bigger targets: deliberately weak practice apps such as DVWA or OWASP Juice
Shop, in a virtual machine on a private network. Never expose them online.

Check yourself: why is --bind 127.0.0.1 safer than leaving it out?
Because without it, every device on your network could open that folder.
