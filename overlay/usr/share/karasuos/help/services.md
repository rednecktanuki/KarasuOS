# Services (background programs)
KarasuOS uses runit, so there is no systemctl.

  sudo sv status /var/service/*             show all services
  sudo sv restart <name>                    restart one
  sudo ln -s /etc/sv/<name> /var/service/   turn one on
  sudo rm /var/service/<name>               turn one off
