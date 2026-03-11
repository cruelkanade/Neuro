import asyncio
import os
import tempfile
import threading
import time

import edge_tts
from pydub import AudioSegment
from pydub.playback import play

from constants import *


class TTS:
    def __init__(self, signals):
        self.signals = signals
        self.API = self.API(self)
        self.enabled = True
        self._stop_flag = False

        # 日语女声
        self.voice = "ja-JP-NanamiNeural"
        # 中文女声可改成：
        # self.voice = "zh-CN-XiaoxiaoNeural"

        self.signals.tts_ready = True

    def play(self, message):
        if not self.enabled:
            return

        if not message or not message.strip():
            return

        self.signals.sio_queue.put(("current_message", message))
        self._stop_flag = False

        thread = threading.Thread(target=self._play_worker, args=(message,), daemon=True)
        thread.start()

    def _play_worker(self, message):
        self.audio_started()
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(suffix=".mp3")
            os.close(fd)

            asyncio.run(self._synthesize_to_file(message, tmp_path))

            if self._stop_flag:
                return

            audio = AudioSegment.from_file(tmp_path, format="mp3")
            play(audio)

        except Exception as e:
            print(f"EdgeTTS error: {e}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            self.audio_ended()

    async def _synthesize_to_file(self, message, out_path):
        communicate = edge_tts.Communicate(text=message, voice=self.voice, rate="+0%", volume="+0%")
        await communicate.save(out_path)

    def stop(self):
        self._stop_flag = True
        self.signals.AI_speaking = False

    def audio_started(self):
        self.signals.AI_speaking = True

    def audio_ended(self):
        self.signals.last_message_time = time.time()
        self.signals.AI_speaking = False

    class API:
        def __init__(self, outer):
            self.outer = outer

        def set_TTS_status(self, status):
            self.outer.enabled = status
            if not status:
                self.outer.stop()
            self.outer.signals.sio_queue.put(("TTS_status", status))

        def get_TTS_status(self):
            return self.outer.enabled

        def abort_current(self):
            self.outer.stop()
