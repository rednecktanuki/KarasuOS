# Files and folders: copy, move, find and permissions
  ls -la                     show everything here
  cp -r <from> <to>          copy
  mv <from> <to>             move or rename
  find ~ -iname '*word*'     find by name
  grep -rn 'text' .          find by what is inside
  chmod u+x <file>           let yourself run a script
  chown <user> <file>        change the owner (needs sudo)

rm deletes for good. There is no bin to rescue it from. The file manager's
Delete key uses the bin, so prefer that when unsure.
