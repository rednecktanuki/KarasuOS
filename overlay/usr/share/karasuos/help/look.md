# Customize the look: theme, wallpaper, taskbar, icons and fonts
Open the menu, then KarasuOS Settings: Karasu, wallpaper, desktop icons,
taskbar, status panel and sounds.
  karasu-settings desktop     straight to one page

For everything else:
Open the menu, then Settings:
  Appearance        theme, icons and fonts
  Desktop           wallpaper
  Window Manager    window borders and keyboard shortcuts
  Panel             the taskbar: size, position and what is on it

Made a mess of the taskbar? These four lines put the KarasuOS one back:
  xfce4-panel --quit
  pkill xfconfd
  cp /etc/skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml ~/.config/xfce4/xfconf/xfce-perchannel-xml/
  xfce4-panel &
