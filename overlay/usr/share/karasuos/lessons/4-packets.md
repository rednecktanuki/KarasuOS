# Lesson 4: Watch traffic (tcpdump and tshark packets)
Only use this on your own machines, coursework, or systems you have written permission to test.

Traffic travels in packets. You can read your own as they pass:
  sudo tcpdump -i lo -A port 8000       show the lab server's traffic as text

Load http://127.0.0.1:8000 while it runs. You can read the whole page,
because http is not encrypted.

Save some and study it later:
  sudo tcpdump -i lo -w ~/lab/web.pcap port 8000
  tshark -r ~/lab/web.pcap

Now watch a normal https site the same way (use your real interface from
"ip link", and port 443). You see who is talking, but not what they say.

Lesson: encryption hides the content, not the fact of the conversation.
