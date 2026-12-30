# Disk space and memory (slow or full laptop)
  df -h /                    space left
  sudo du -xh --max-depth=2 / | sort -h | tail    biggest folders
  free -h                    memory in use
  top                        what is using it (q to quit)

The laptops have 4 GB of memory, and a browser uses the most. Closing tabs
helps more than anything else.
