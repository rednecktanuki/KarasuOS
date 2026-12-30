# Lesson 5: Why weak passwords fall (john, hashes)
Only use this on your own machines, coursework, or systems you have written permission to test.

Systems store a hash, a scrambled fingerprint, instead of your password.
John guesses words, hashes each one, and compares. Make a victim of your own:
  cd ~/lab
  echo "me:$(openssl passwd -6 dragon)" > practice.txt
  printf 'letmein\nsunshine\ndragon\n' > words.txt
  john --wordlist=words.txt practice.txt
  john --show practice.txt

It falls instantly, because "dragon" was in the list. Try again with a random
four-word phrase that isn't in the list.

Defender's view: length beats cleverness, reuse is fatal, and a password
manager plus two-factor login beats this whole lesson.
