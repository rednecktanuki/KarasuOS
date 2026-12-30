# Updating KarasuOS
  karasu-update

It shows what will change and asks first. Back up important files before a
large update, and restart if the kernel (linux) was updated.

Remove old kernels to free space:
  vkpurge list               show kernels that can go
  sudo vkpurge rm all        remove them (keeps the one in use)
