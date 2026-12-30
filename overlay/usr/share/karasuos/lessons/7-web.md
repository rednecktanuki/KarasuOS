# Lesson 7: Check a website for common mistakes (nikto)
Only use this on your own machines, coursework, or systems you have written permission to test.

Nikto asks a web server thousands of nosy questions: old versions, forgotten
files, missing protections. It is loud, and any owner will notice.

Start the lesson 1 server, then:
  curl -I http://127.0.0.1:8000        just the headers
  nikto -h http://127.0.0.1:8000       the full interrogation

Expect complaints about missing security headers. Look up two of them, such
as X-Content-Type-Options and Content-Security-Policy, and what they prevent.

A scanner reports possibilities, not facts. The skill is checking which ones
are real and explaining how to fix them.
