# Installing, finding and removing software (packages, apps)
  xbps-query -Rs <word>      search for an app
  sudo xbps-install -S <app> install it
  sudo xbps-remove -R <app>  remove it and what only it needed

Free disk space afterwards:
  sudo xbps-remove -Oo       clear old downloads and unused packages
