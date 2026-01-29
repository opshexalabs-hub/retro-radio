import vlc

class VLCPlayer:
    def __init__(self):
        self.instance = vlc.Instance(
            "--no-video",
            "--quiet",
            "--no-stats",
            "--no-osd",
        )
        self.player = self.instance.media_player_new()

    def play(self, url):
        media = self.instance.media_new(url)
        media.parse_with_options(vlc.MediaParseFlag.network, timeout=3000)
        self.player.set_media(media)
        self.player.play()

    def stop(self):
        self.player.stop()

    def set_volume(self, volume):
        self.player.audio_set_volume(volume)

    def toggle_mute(self):
        self.player.audio_set_mute(not self.player.audio_get_mute())
