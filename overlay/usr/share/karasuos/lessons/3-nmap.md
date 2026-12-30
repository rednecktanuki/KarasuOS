# Lesson 3: Map a machine with nmap (scan ports)
Only use this on your own machines, coursework, or systems you have written permission to test.

Nmap asks each port "anyone home?" and reports the answer.
  nmap 127.0.0.1                 the 1,000 most common ports
  nmap -p 8000 -sV 127.0.0.1     one port, and which program is behind it
  nmap -sn 192.168.1.0/24        which devices are on YOUR home network

Reading it:
  open       a program answered
  closed     nobody listening, but the machine replied
  filtered   a firewall ate the question

Exercise: start the lesson 1 server, scan port 8000, stop it, scan again.
Then scan this laptop from another of your machines. KarasuOS's firewall
should make almost everything "filtered". That is what good looks like.
