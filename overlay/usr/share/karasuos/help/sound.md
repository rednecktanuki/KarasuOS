# Sound, audio, volume and speakers
Easiest: the speaker icon in the taskbar.

  wpctl status                                   list speakers and microphones
  wpctl set-volume @DEFAULT_AUDIO_SINK@ 50%      set the volume
  wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle     mute or unmute
  wpctl set-default <number>                     use another device

No sound at all? Log out and back in, which restarts the sound system.

KarasuOS's own sounds: karasu-settings sounds. A virtual machine often has no
sound card at all, and then nothing can play.
